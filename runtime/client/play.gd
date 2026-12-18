extends "res://landscape.gd"
## Play only local, prepared inputs. The native VM owns every world change.
const ENTRY := ["510", "452"]
const DISPATCH_SECONDS := 0.1  # Client pacing only. A dispatch is not a physics frame.
const GOLD := Color("ffe6a1")
const MINT := Color("92f3d9")
const BLUE := Color("76d8ff")
const CORAL := Color("ff9965")
const Resident := preload("res://resident.gd")
const IntroRig := preload("res://intro_rig.gd")
var resident_models := {}
var resident_checksums := {}
var clip_checksum := ""
var locations := {}  # Stable world keys to displayed nodes, never native pointers.
var targets: Array = []
var villagers: Array[String] = []
var follow := ""
var watching_flight := false
const FREE_FOV := 43.0
const SCENE_FOV := 56.0
const FOLLOW_FOV := 70.0
var previous_pose: Array = []
var cut_after := -1
var menu: PopupMenu
var slot_dir: String
var snapshot := {}
var state_hash := ""
var dirty := false
var running := false
var pending_time := 0.0
var focus_index := -1
var highlight_key := ""
var notice := Label.new()
var clock_label := Label.new()
var goal_label := Label.new()
var play_button := Button.new()
var save_button := Button.new()
var load_button := Button.new()
var step_button := Button.new()
var cycle_button := Button.new()
var confirm := ConfirmationDialog.new()
var pending: Callable
var recovering := false
var requested := -1
var last_error := ""
var effects_shown := 0
var audio_started := 0
var speech_started := 0
var speakers: Array[AudioStreamPlayer] = [null, null]
var pending_voices: Array[int] = [0, 0]
var speech_bus: StringName = &"Master"
var cinema := CanvasLayer.new()
var fade_layer := ColorRect.new()
var movie := preload("res://intro_movie.gd").new()
var trail := preload("res://intro_trail.gd").new()
var intro_hand := preload("res://intro_hand.gd").new()
var fade_opacity := 0.0
var upper := ColorRect.new()
var lower := ColorRect.new()
var rendered_phase := 0
var active_audio: Array[Node] = []
var shutting_down := false
var session_root := Node3D.new()
var sea := ShaderMaterial.new()
var opened_at := 0
var last_action := ""
var first_time := 0
var open_usec := 0
var frame_stamps := PackedInt64Array()
var dispatch_usec := PackedInt64Array()
var save_usec := 0
var preparing := false


func send(command: String) -> Dictionary:
    var raw: String = ClassDB.class_call_static("SessionKernel", "play_v1", command)
    var reply: Variant = JSON.parse_string(raw)
    if not reply is Dictionary or not reply.get("ok", false):
        running = false
        last_error = str(reply.get("error", "Comandă refuzată.")) if reply is Dictionary else "Răspuns invalid."
        tell(last_error, true)
        return {}
    return reply


func tell(message: String, error := false) -> void:
    notice.text = message
    notice.add_theme_color_override("font_color", CORAL if error else GOLD)
    notice.tooltip_text = message


func launch(args: PackedStringArray) -> void:
    if args.size() < 3 or args.size() > 5 or not ClassDB.class_exists("SessionKernel"):
        stop("expected --play WORLD SAVE_DIRECTORY [bw120|ci] [--verify|--resume-test]")
        return
    folder = args[1]
    slot_dir = args[2]
    var index := EDITIONS.find(args[3]) if args.size() >= 4 else 0
    verifying = args.size() == 5
    if index < 0 or (verifying and args[4] not in ["--verify", "--resume-test"]):
        stop("unknown play option")
        return
    if not folder.is_absolute_path() or not slot_dir.is_absolute_path() or not DirAccess.dir_exists_absolute(folder) or not DirAccess.dir_exists_absolute(slot_dir):
        stop("Use absolute paths to existing world and save directories.")
        return
    if verifying and args[4] == "--verify" and not DirAccess.get_files_at(slot_dir).is_empty():
        stop("Verification needs an empty temporary save directory.")
        return
    var window := get_window()
    window.title = "Black & White  /  Creature Isle   ·   Sesiune locală"
    Engine.max_fps = 60
    if DisplayServer.get_name() == "headless":
        # A dummy 64x64 window would put the HUD over the entire pick area.
        window.content_scale_size = Vector2i(1024, 720)
        window.content_scale_mode = Window.CONTENT_SCALE_MODE_VIEWPORT
    else:
        await RenderingServer.frame_post_draw
        var usable := DisplayServer.screen_get_usable_rect()
        window.size = window.size.min((usable.size - Vector2i(44, 90)).max(Vector2i(480, 320)))
        window.position = usable.position + (usable.size - window.size) / 2
        if verifying and not await stable_viewport():
            stop("unstable viewport")
            return
    get_tree().auto_accept_quit = false
    add_child(surface)
    add_child(camera)
    camera.current = true
    camera.fov = FREE_FOV
    camera.near = 0.25
    camera.far = 60000
    var horizon := ProceduralSkyMaterial.new()
    horizon.sky_top_color = Color("377bb6")
    horizon.sky_horizon_color = Color("f5e8ce")
    horizon.ground_horizon_color = Color("bbdadc")
    horizon.ground_bottom_color = Color("266982")
    horizon.sky_curve = 0.32
    horizon.ground_curve = 0.12
    var sky := Sky.new()
    sky.sky_material = horizon
    camera.environment = Environment.new()
    camera.environment.background_mode = Environment.BG_SKY
    camera.environment.sky = sky
    camera.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    camera.environment.ambient_light_color = Color("45566a")
    var water := MeshInstance3D.new()
    var plane := PlaneMesh.new()
    plane.size = Vector2(28000,28000)
    sea.shader = preload("res://sea.gdshader")
    water.mesh = plane
    water.position = Vector3(2048,-0.025,2048)
    water.material_override = sea
    add_child(water)
    add_child(session_root)
    add_child(trail)
    add_child(intro_hand)
    for i in 2:
        var light := DirectionalLight3D.new()
        light.light_cull_mask = 2
        light.light_energy = 1.18 if i == 0 else 0.62
        light.light_color = Color("fff3dc") if i == 0 else Color("cce4ff")
        light.rotation_degrees = Vector3(-42, -38 if i == 0 else 142, 0)
        add_child(light)
    get_viewport().audio_listener_enable_3d = true
    add_child(cinema)
    cinema.layer = 0
    cinema.add_child(fade_layer)
    fade_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
    fade_layer.visible = false
    for band in [upper, lower]:
        band.color = Color.BLACK
        band.mouse_filter = Control.MOUSE_FILTER_IGNORE
        cinema.add_child(band)
    cinema.add_child(movie)
    movie.completed.connect(finish_intro)
    RenderingServer.frame_post_draw.connect(rendered)
    build_hud()
    get_viewport().size_changed.connect(resize_hud)
    resize_hud()
    if not enter(index):
        if verifying:
            stop(last_error)
        return
    if DisplayServer.get_name() != "headless":
        await prepare_view()
    if verifying:
        await preload("res://play_check.gd").verify(self, args[4] == "--resume-test")


func prepare_view() -> void:
    # Render the landscape, lit and transparent surfaces under a loading
    # screen. Keep the start-up cost in open_usec and the simulation parked.
    preparing = true
    var autoplay := running
    running = false
    var cover := ColorRect.new()
    cover.color = Color("102330")
    hud.add_child(cover)
    cover.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var label := Label.new()
    label.text = "Se pregătește insula…"
    label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
    label.add_theme_color_override("font_color", GOLD)
    cover.add_child(label)
    label.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var warm := Resident.new()
    warm.build(1)
    camera.add_child(warm)
    if resident_models.has(49):
        warm.use_model(resident_models[49],1.0)
    var floor_sample := TriangleMesh.new()
    floor_sample.create_from_faces(PackedVector3Array([Vector3(-3,-1,-2), Vector3(3,-1,-2), Vector3(0,-1,-7)]))
    warm.present(Vector3(0,-1,-4), false, [0,0,0], [], floor_sample)
    var band := ring(warm,0.8,0.1,GOLD)
    var child: Resident
    if resident_models.has(52):
        child = Resident.new()
        child.build(2)
        camera.add_child(child)
        child.use_model(resident_models[52],0.7)
        child.position = Vector3(1,-1,-4)
    band.rotation.x = PI/2.0
    await RenderingServer.frame_post_draw
    await RenderingServer.frame_post_draw
    camera.remove_child(warm)
    warm.queue_free()
    if child:
        camera.remove_child(child)
        child.queue_free()
    cover.queue_free()
    open_usec = Time.get_ticks_usec() - opened_at
    running = autoplay
    preparing = false
    refresh()


func build_hud() -> void:
    add_child(hud)
    hud.add_child(inspector)
    inspector.hide()
    var line := bar(false)
    line.add_theme_constant_override("separation", 8)
    for i in 2:
        var button := Button.new()
        command_button(line, button, TITLE[i], "Schimbă ediția  ·  %d" % (i+1), switch_to.bind(i))
        button.add_theme_color_override("font_disabled_color", MINT)
        tabs.append(button)
    line.add_child(status)
    status.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    status.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    status.clip_text = true
    command_button(line, play_button, "Continuă", "Pornire sau pauză  ·  Spațiu", toggle)
    command_button(line, step_button, "+1", "Avansează o actualizare  ·  Punct", single)
    command_button(line, save_button, "Salvează", "Salvează  ·  F5", save)
    command_button(line, load_button, "Reia", "Încarcă  ·  F9   /   Generația anterioară  ·  Shift + F9", reload_game)
    var options := MenuButton.new()
    options.text = "Meniu"
    options.focus_mode = Control.FOCUS_NONE
    line.add_child(options)
    menu = options.get_popup()
    for title in ["De la început", "Restabilește copia anterioară", "Vedere de ansamblu   R", "Ascunde meniurile   H", "Ieși   Esc"]:
        menu.add_item(title)
    menu.add_item("Urmărește un sătean   V")
    menu.set_item_disabled(5, true)
    menu.add_check_item("Camera scenariului   C")
    menu.set_item_disabled(6, true)
    menu.add_item("Reperul hărții   B")
    menu.set_item_disabled(7, true)
    menu.add_item("Traseele balenelor   M")
    menu.set_item_disabled(8, true)
    menu.id_pressed.connect(menu_command)
    var footer := bar(true)
    footer.add_theme_constant_override("separation", 16)
    command_button(footer, cycle_button, "Următorul", "Centrează următorul obiect  ·  Tab", cycle)
    var column := VBoxContainer.new()
    column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    footer.add_child(column)
    column.add_child(notice)
    notice.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
    column.add_child(help)
    help.add_theme_font_size_override("font_size", 13)
    help.add_theme_color_override("font_color", Color("adc5cf"))
    help.clip_text = true
    clock_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    clock_label.add_theme_color_override("font_color", MINT)
    footer.add_child(clock_label)
    var badge := StyleBoxFlat.new()
    badge.bg_color = Color("101b26ed")
    badge.set_corner_radius_all(8)
    badge.set_content_margin_all(12)
    goal_label.add_theme_stylebox_override("normal", badge)
    goal_label.position = Vector2(22, 72)
    goal_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
    goal_label.hide()
    hud.add_child(goal_label)
    hud.add_child(confirm)
    confirm.confirmed.connect(func(): pending.call())
    confirm.canceled.connect(func(): pending = Callable())


func command_button(row: HBoxContainer, button: Button, title: String, hint: String, action: Callable) -> void:
    row.add_child(button)
    button.focus_mode = Control.FOCUS_NONE
    button.text = title
    button.tooltip_text = hint
    button.pressed.connect(action)
    button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND


func resize_hud() -> void:
    update_bands()
    var width := get_viewport().get_visible_rect().size.x
    for i in 2:
        tabs[i].text = TITLE[i] if width >= 820 else ["BW", "CI"][i]
    clock_label.visible = width >= 620
    status.visible = width >= 820
    help.visible = width >= 600
    point_hint()
    step_button.visible = width >= 540
    cycle_button.text = "Următorul   Tab" if width >= 640 else "Tab"
    if active >= 0:
        update_camera()


func menu_command(index: int) -> void:
    match index:
        0: ask("Revii la început? Salvarea curentă rămâne pe disc până salvezi din nou.", reload_game.bind("restart"))
        1: load_previous()
        2: reset_view(false)
        3: hud.visible = false
        4: leave()
        5: follow_next()
        6: toggle_flight()
        7: visit_beacon()
        8: visit_whale()


func ask(question: String, action: Callable) -> void:
    running = false
    sync_voice(false)
    refresh()
    pending = action
    hud.visible = true
    confirm.title = "Sesiune locală"
    confirm.dialog_text = question
    confirm.ok_button_text = "Continuă"
    confirm.cancel_button_text = "Renunță"
    confirm.popup_centered()


func terrain_height(index: int, height: float) -> float:
    # The BW shore camera and walkers filter the first four altitude
    # levels before interpolating each face. Use the same vertices for
    # rendering and picking. Leave dry edit handles and CI unchanged.
    return 0.0 if index == 0 and height < 3.5 * 0.67 else height


func enter(index: int, restore := false) -> bool:
    requested = index
    running = false
    opened_at = Time.get_ticks_usec()
    var request := PackedStringArray(["restore" if restore else "open", EDITIONS[index], ENTRY[index], folder, slot_dir])
    var reply := send("\t".join(request))
    if reply.is_empty():
        if last_error == "Replay diverged.":
            tell("Salvarea diferă la reluare. Încearcă Shift + F9 sau versiunea în care ai salvat.", true)
        else:
            tell("Deschidere refuzată. %s  ·  Shift + F9 pentru copia anterioară." % last_error, true)
        refresh()
        return false
    expected_mesh = reply.state.mesh
    if not select(index) or not apply_near(reply.get("near", "")):
        send("close")
        last_error = "Terenul nu corespunde sesiunii."
        stop(last_error)
        return false
    recovering = restore
    if not load_models(reply.get("rigs",{}), reply.get("clips","")):
        return false
    apply_state(reply, true)
    open_usec = Time.get_ticks_usec() - opened_at
    if not verifying and not snapshot.turns and not restore:
        running = true
    refresh()
    return true


func load_models(checksums: Dictionary, animation_digest: String) -> bool:
    if resident_checksums == checksums and clip_checksum == animation_digest:
        return true
    var loaded := {}
    var clips := {}
    if not animation_digest.is_empty():
        if not checksums.is_empty():
            clips = IntroRig.read_clips(folder,animation_digest)
        if clips.is_empty():
            send("close")
            last_error = "Animațiile sătenilor nu corespund importului."
            stop(last_error)
            return false
    if not checksums.is_empty():
        for role in [49,52,53]:
            var data := IntroRig.read_local(folder,role,checksums.get(str(role),""))
            if data.is_empty():
                send("close")
                last_error = "Modelul pentru săteanul %d nu corespunde importului." % role
                stop(last_error)
                return false
            if not clips.is_empty():
                data["clips"] = clips
            loaded[role] = data
    resident_models = loaded
    resident_checksums = checksums
    clip_checksum = animation_digest
    return true


func apply_near(checksum: String) -> bool:
    if not checksum:
        return true
    var file := FileAccess.open(folder.path_join(EDITIONS[active] + ".near.png"), FileAccess.READ)
    if not file or file.get_length() > 48*1024*1024 or file.get_length() < 33:
        return false
    var raw := file.get_buffer(file.get_length())
    var context := HashingContext.new()
    context.start(HashingContext.HASH_SHA256)
    if context.update(raw) != OK or context.finish().hex_encode() != checksum:
        return false
    var dimensions := StreamPeerBuffer.new()
    dimensions.big_endian = true
    dimensions.data_array = raw.slice(16, 24)
    var expected := Vector2i(int(last_report.atlas[0])*2, int(last_report.atlas[1])*2)
    if expected.x == 0 or Vector2i(dimensions.get_u32(), dimensions.get_u32()) != expected:
        return false
    var tile := Image.new()
    if tile.load_png_from_buffer(raw) != OK or tile.get_size() != expected or tile.get_format() != Image.FORMAT_RGBA8:
        return false
    if tile.generate_mipmaps() != OK:
        return false
    var material := ShaderMaterial.new()
    material.shader = preload("res://play_surface.gdshader")
    material.set_shader_parameter("island", surface.material_override.albedo_texture)
    material.set_shader_parameter("detail", ImageTexture.create_from_image(tile))
    surface.material_override = material
    return true


func switch_to(index: int) -> void:
    if index == active or confirm.visible:
        return
    if dirty:
        ask("Schimbi ediția fără să salvezi modificările?", enter.bind(index))
    else:
        enter(index)


func save() -> void:
    if active < 0:
        return
    running = false
    sync_voice(false)
    if movie.visible:
        var position := maxi(movie.position_frame(),int(snapshot.film_frame))
        var frozen := send("intro\t%d\t%d" % [snapshot.turns,position])
        if frozen.is_empty():
            return
        snapshot = frozen.state
        state_hash = frozen.hash
    var started := Time.get_ticks_usec()
    var answer := send("save")
    save_usec = Time.get_ticks_usec() - started
    if not answer.is_empty():
        dirty = false
        recovering = false
        tell("Sesiune salvată. F9 redeschide acest punct.")
    refresh()


func load_previous() -> void:
    if requested >= 0 and requested != active:
        ask("Deschizi copia anterioară a ediției selectate?", enter.bind(requested, true))
    else:
        ask("Revii la copia anterioară? F5 o va face din nou salvarea principală.", reload_game.bind("previous"))


func reload_game(command := "load", discard := false) -> void:
    if active < 0:
        return
    if dirty and command == "load" and not discard:
        ask("Încarci ultima salvare și renunți la modificările nesalvate?", reload_game.bind("load", true))
        return
    running = false
    var result := send(command)
    if not result.is_empty():
        if not load_models(result.get("rigs",{}), result.get("clips","")):
            return
        recovering = command == "previous"
        apply_state(result, true)
        if command == "restart":
            running = true
        elif recovering:
            tell("Copie anterioară recuperată. Salvează cu F5 pentru a o păstra.")
    refresh()


func leave() -> void:
    if dirty:
        ask("Ieși fără să salvezi modificările?", finish)
    else:
        finish()


func silence() -> void:
    movie.clear()
    speakers.fill(null)
    pending_voices.fill(0)
    for sound in active_audio:
        if not is_instance_valid(sound):
            continue
        if sound is AudioStreamPlayer:
            sound.stop()
            sound.stream = null
        else:
            for emitter in sound.get("voices"):
                emitter.stop()
                emitter.stream = null
        sound.queue_free()
    active_audio.clear()


func finish() -> void:
    if shutting_down:
        return
    shutting_down = true
    running = false
    silence()
    send("close")
    if audio_started or speech_started or snapshot.has("film_frame"):
        # Give the audio thread a chance to release its playback references.
        await get_tree().create_timer(0.15).timeout
    get_tree().quit()


func _notification(what: int) -> void:
    if what == NOTIFICATION_WM_CLOSE_REQUEST and is_inside_tree():
        if not confirm.visible:
            leave()


func _exit_tree() -> void:
    if ClassDB.class_exists("SessionKernel"):
        ClassDB.class_call_static("SessionKernel", "play_v1", "close")


func sync_voice(audible: bool) -> void:
    movie.pause_media(not audible)
    if not snapshot.has("voice_cursor"):
        return
    for channel in speakers.size():
        if audible and pending_voices[channel]:
            var start := pending_voices[channel] - 1
            pending_voices[channel] = 0
            for index in range(snapshot.speech.size()-1, -1, -1):
                var row: Array = snapshot.speech[index]
                if int(int(row[4]) in [59,62]) == channel:
                    play_speech(row, start, true)
                    break
        if is_instance_valid(speakers[channel]):
            speakers[channel].stream_paused = not audible


func toggle() -> void:
    if snapshot.is_empty() or snapshot.ended:
        return
    running = not running
    sync_voice(running)
    if not running:
        trail.sample(1.0)
    # Keep the last frame phase across a pause. Wall time spent in the menu
    # does not count towards either the next update or the display transition.
    refresh()


func single() -> void:
    if not snapshot.is_empty() and not snapshot.ended and not movie.visible:
        running = false
        pending_time = 0.0
        rendered_phase = 0
        advance()


func rendered() -> void:
    if verifying and running and frame_stamps.size() < 512:
        frame_stamps.append(Time.get_ticks_usec())
    if running and snapshot.has("display"):
        rendered_phase = clampi(floori(pending_time * 1000.0), 0, 99)
    elif running and snapshot.has("camera_phase"):
        rendered_phase = clampi(floori(pending_time * 1000000.0), 0, 99999)


func update_bands() -> void:
    # Keep controls and free inspection accessible throughout a scripted
    # fade. Only the script camera draws this part of the BW presentation.
    var widescreen := snapshot.has("display")
    fade_layer.visible = watching_flight and fade_opacity > 0.0
    cinema.visible = widescreen or fade_layer.visible or movie.visible
    if movie.visible:
        movie.layout(get_viewport().get_visible_rect().size)
    upper.visible = widescreen
    lower.visible = widescreen
    if fade_layer.visible:
        fade_layer.size = get_viewport().get_visible_rect().size
        fade_layer.color = Color(0,0,0,fade_opacity)
    if not widescreen:
        return
    var view: Vector2 = get_viewport().get_visible_rect().size
    var d: Dictionary = snapshot.display
    var elapsed := float(d.progress)
    if running:
        var since := maxf(0.0, snapshot.turns * 100.0 + pending_time * 1000.0 - d.ms)
        elapsed += since if d.target else -since
    var fraction := clampf(elapsed / float(d.duration), 0.0, 1.0)
    var height := floorf(maxf(0, view.y - view.x * 9.0 / 16.0) * fraction * 0.5)
    upper.size = Vector2(view.x, height)
    lower.size = upper.size
    lower.position = Vector2(0, view.y - height)


func _process(delta: float) -> void:
    if not running:
        return
    if movie.visible:
        if not dirty and movie.position_frame() > int(snapshot.film_frame):
            dirty = true
            refresh()
        return
    pending_time += delta
    while running and pending_time >= DISPATCH_SECONDS:
        pending_time -= DISPATCH_SECONDS
        advance()
        rendered_phase = 0
        if movie.visible:
            pending_time = 0
            return
    if watching_flight:
        show_flight()
    if snapshot.has("intro_effect"):
        trail.sample(clampf(pending_time/DISPATCH_SECONDS,0,1) if running and not previous_pose.is_empty() else 1.0)
    if running and snapshot.has("intro_hand"):
        var hand: Dictionary = snapshot.intro_hand
        # The engine owns the clip and any discontinuous seek. Only move
        # the animation within this dispatch, including the 1500 ms hold.
        var ms := float(hand.elapsed_ms) + pending_time*1000.0
        if hand.id == 2 and snapshot.has("intro_effect"):
            ms = maxf(0.0,float(snapshot.intro_effect.elapsed_ms) + pending_time*1000.0 - 10367.0)
        intro_hand.sample(int(hand.id),minf(ms,765.0 if hand.id == 2 else 3065.0))
    if running and (snapshot.has("resident_animations") or not clip_checksum.is_empty()):
        for key in villagers:
            var figure: Resident = locations[key]
            figure.sample_gesture(snapshot.turns + pending_time/DISPATCH_SECONDS)
    sea.set_shader_parameter("seconds",snapshot.turns*DISPATCH_SECONDS+pending_time)
    update_bands()


func finish_intro() -> void:
    if shutting_down or not snapshot.get("intro",{}).get("pending",false):
        return
    pending_time = 0
    rendered_phase = 0
    var reply := send("intro\t%d\t%d" % [snapshot.turns,movie.FRAMES])
    if not reply.is_empty():
        apply_state(reply,false)
        if not snapshot.ended:
            tell("După film   ·   C pentru cameră   ·   Spațiu pentru pauză")
    refresh()


func advance(chosen := 0) -> void:
    if movie.visible:
        return
    var started := Time.get_ticks_usec() if verifying else 0
    # A manual step after reload must also release the saved playback cursor.
    if not running:
        sync_voice(true)
    var command := "pick" if chosen else "step"
    var value := chosen if chosen else 1
    if snapshot.has("display"):
        command = "frame"
        value = rendered_phase
    var request := "%s\t%d\t%d" % [command, snapshot.turns, value]
    if snapshot.has("camera_phase"):
        request = "shot\t%d\t%d\t%d" % [snapshot.turns, chosen, rendered_phase]
    if snapshot.has("voice_cursor"):
        request = "mix\t%d\t%d\t%d\t%d" % [snapshot.turns,chosen,rendered_phase,voice_position()]
        if snapshot.has("extra_cursor"):
            request += "\t%d" % voice_position(1)
    var reply := send(request)
    if not reply.is_empty():
        apply_state(reply, false)
    refresh()
    if verifying and dispatch_usec.size() < 512:
        dispatch_usec.append(Time.get_ticks_usec() - started)


func refresh() -> void:
    if tabs.size() < 2:
        return
    play_button.disabled = active < 0 or snapshot.ended
    step_button.disabled = play_button.disabled or movie.visible
    save_button.disabled = active < 0 or not dirty
    load_button.disabled = active < 0
    cycle_button.disabled = targets.is_empty() or movie.visible
    play_button.text = "Pauză" if running else "Continuă"
    if active < 0:
        return
    var mode := "Oprit" if snapshot.ended else ("Rulează" if running else "Pauză")
    menu.set_item_disabled(5, villagers.is_empty())
    menu.set_item_disabled(6, not snapshot.has("camera_pose"))
    menu.set_item_checked(6, watching_flight)
    menu.set_item_disabled(7, not targets.has("beacon"))
    menu.set_item_disabled(8, not targets.has("whale-21"))
    if watching_flight and not running:
        previous_pose = []
        show_flight()
    var counts := "%d obiecte" % snapshot.objects.size()
    if not villagers.is_empty():
        counts += "   ·   %d săteni" % villagers.size()
    if snapshot.has("created_towns"):
        counts += "   ·   %d localități" % snapshot.created_towns.size()
    if snapshot.has("beacon"):
        counts += "   ·   Reper aprins" if snapshot.beacon.lit else "   ·   Reper   B"
    status.text = "%s   ·   %s%s" % [mode, counts, "   ·   nesalvat" if dirty else ""]
    clock_label.text = "Pasul %d   ·   %s" % [snapshot.turns, "CI calibrat" if snapshot.calibrated else TITLE[active]]
    if snapshot.has("display"):
        clock_label.text = "Pasul %d   ·   CI %s   ·   %d ms" % [
            snapshot.turns, "calibrat" if snapshot.calibrated else "", snapshot.display.ms]
    clock_label.tooltip_text = "Script %d   ·   PC %d   ·   %d instrucțiuni" % [snapshot.script, snapshot.pc, snapshot.instructions]
    goal_label.visible = snapshot.has("goal")
    if goal_label.visible:
        var goal: Dictionary = snapshot.goal
        var prompt := "Alege simboluri aurii diferite"
        if snapshot.has("beacon"):
            prompt = "Alege simboluri diferite   ·   B pentru reper"
        if goal.complete:
            prompt = "Obiectiv îndeplinit"
        goal_label.text = "%s   ·   %d / %d" % [prompt, goal.picks.size(), goal.target]
        goal_label.add_theme_color_override("font_color", MINT if goal.complete else GOLD)
        goal_label.reset_size()


func apply_state(reply: Dictionary, reset: bool) -> void:
    var prior_speech: int = snapshot.get("speech", []).size()
    var prior_sounds: int = 0 if snapshot.is_empty() else snapshot.sounds.size()
    var prior_effects: int = 0 if snapshot.is_empty() else snapshot.effects.size()
    # Residents can enter a turn before the first selectable group. Keep
    # the automatic stop at the first interaction, even when following one.
    var appeared := targets.size() == villagers.size() or reset
    previous_pose = snapshot.get("camera_pose", []) if watching_flight and not reset else []
    var previous_stage: int = snapshot.get("shore_camera",[0,0])[1]
    snapshot = reply.state
    fade_opacity = clampf(float(reply.get("fade_opacity",0.0)),0.0,1.0)
    if snapshot.has("camera_follow"):
        var cut: Array = snapshot.camera_follow
        if snapshot.turns == cut[1] + 1 or (cut[2] and snapshot.turns == cut[2] + 1):
            previous_pose = []
    # A cut takes effect on the first update after its commands. Never
    # blend the old shoreline view with a new pair of camera anchors.
    if reset:
        cut_after = -1
    var stage: int = snapshot.get("shore_camera",[0,0])[1]
    if previous_stage != stage and stage in [1,5,6,7,9,11,12,15,16]:
        cut_after = int(snapshot.turns)
    if cut_after >= 0 and snapshot.turns == cut_after+1:
        previous_pose = []
        cut_after = -1
    if reset or not snapshot.has("camera_pose"):
        stop_flight()
    state_hash = reply.hash
    dirty = reply.dirty
    if reset:
        pending_time = 0
        rendered_phase = 0
        if not trail.configure(folder,reply.get("trail","")):
            running = false
            silence()
            stop("Efectul de după film nu corespunde importului local.")
            return
        if not intro_hand.configure(folder,reply.get("hand","")):
            running = false
            silence()
            stop("Modelul mâinii nu corespunde importului local.")
            return
        focus_index = -1
        highlight_key = ""
        follow = ""
        silence()
        pending_voices[0] = int(snapshot.get("voice_cursor", 0))
        pending_voices[1] = int(snapshot.get("extra_cursor", 0))
        for node in session_root.get_children():
            session_root.remove_child(node)
            node.queue_free()
        locations.clear()
        tell("Sesiune locală în lucru   ·   Spațiu pentru a porni sau a opri")
        if reply.get("upgraded", false):
            tell("Scenă reluată din versiunea anterioară   ·   F5 pentru noua salvare")
    sync_world(reply.residents)
    trail.sync(snapshot,reset)
    var hand_pose: Dictionary = snapshot.get("intro_hand",{})
    if not hand_pose.is_empty():
        var point: Array = hand_pose.position
        intro_hand.position = Vector3(point[0],point[1],point[2])
        intro_hand.rotation.y = float(hand_pose.yaw)
        intro_hand.scale = Vector3.ONE*float(hand_pose.scale)
    if not intro_hand.sample(int(hand_pose.get("id",0)),float(hand_pose.get("elapsed_ms",0))):
        running = false
        silence()
        stop("Poziția mâinii este în afara animației importate.")
        return
    point_hint()
    if appeared and targets.size() > villagers.size():
        running = false
        focus_index = -1
        cycle()
        if not first_time:
            first_time = Time.get_ticks_usec() - opened_at
    if not reset:
        for i in range(prior_effects, snapshot.effects.size()):
            var row: Array = snapshot.effects[i]
            var key := "object-%d" % row[2]
            if locations.has(key):
                pulse(locations[key], row[3])
        for i in range(prior_sounds, snapshot.sounds.size()):
            play_sound(snapshot.sounds[i])
        var lines: Array = snapshot.get("speech", [])
        for i in range(prior_speech, lines.size()):
            play_speech(lines[i])
    if not movie.sync(folder,reply,running):
        running = false
        silence()
        stop("Filmul sau muzica nu corespunde importului local.")
        return
    # A film hid the world while loading. The free camera would point
    # at the first selection instead of the actors after the last frame.
    if reset and not watching_flight and snapshot.has("camera_pose") and (
            movie.visible or snapshot.has("intro_effect") or snapshot.has("intro_hand")):
        toggle_flight()
    if movie.visible:
        tell("Film   ·   Spațiu pentru pauză și reluare   ·   F5 pentru salvare")
    update_bands()
    if snapshot.ended:
        running = false
        var reason := str(snapshot.stop)
        if reason == "random_state_required":
            reason = "Este necesară starea inițială a generatorului aleatoriu"
        elif reason == "learning_context":
            reason = "Următoarea regulă de învățare este în lucru"
        elif reason == "worker_focus_context":
            reason = "Orientarea săteanului în mers este în lucru"
        elif reason == "push_encoding":
            reason = "Următoarea încărcare de date este în lucru"
        elif reason == "reference_index":
            reason = "Următoarea referință de obiect este în lucru"
        elif reason == "call_context":
            reason = "Următoarea operație din script este în lucru"
        elif reason == "camera_move_order":
            reason = "Următoarea mișcare de cameră din script este în lucru"
        elif reason == "town_companion_property_unverified":
            reason = "Următoarea proprietate a creaturii este în lucru"
        elif reason == "companion_property_value":
            reason = "Următoarea modificare a creaturii este în lucru"
        elif reason == "wait_context":
            reason = "Următoarea așteptare din script este în lucru"
        elif reason == "loop_jump":
            reason = "Următorul ciclu de interacțiune este în lucru"
        elif reason == "unbound_sys" and snapshot.operand == 458:
            reason = "Verificarea finalului replicii este în lucru"
        elif reason == "detail_mode_unverified":
            reason = "Următoarea schimbare a înfățișării săteanului este în lucru"
        elif reason == "resident_rate_timing":
            reason = "Schimbarea vitezei după oprirea săteanului este în lucru"
        elif reason == "resident_rate":
            reason = "Schimbarea vitezei în mers este în lucru"
        elif reason == "speech_binding_required":
            reason = "Următoarea replică lipsește din lumea importată"
        elif reason == "speech_variant":
            reason = "Următoarea cerere de voce este în lucru"
        elif reason == "unbound_sys" and snapshot.operand == 203 and active == 0:
            reason = "Secvența video este în lucru   ·   C pentru cameră liberă"
        elif reason == "unverified_special" and snapshot.operand == 326 and active == 0:
            reason = "Filmul s-a încheiat. Următoarea apariție din scenă este în lucru"
        elif reason == "watch_action_required" and active == 1:
            reason = "Următoarea acțiune pe șantier este în lucru"
        elif reason == "watch_foundation_required" and active == 1:
            reason = "Pentru șantier este necesară geometria fundației"
        elif reason == "abode_wait_order" and active == 1:
            reason = "Următoarea verificare a clădirii este în lucru"
        elif reason == "intro_interface_unverified" and active == 0:
            reason = "Următoarea comandă a mâinii este în lucru"
        elif reason == "intro_hand_model_required" and active == 0:
            reason = "Următorul pas necesită modelul mâinii"
        elif reason == "intro_hand_reposition_required" and active == 0:
            reason = "Următoarea poziție a băiatului este în lucru"
        elif reason == "flock_setting" and active == 0:
            reason = "Pregătirea grupului de întâmpinare este în lucru"
        elif reason == "random_state_required" and active == 0 and snapshot.has("welcome"):
            reason = "Grupul de întâmpinare este pregătit. Alegerea pozițiilor sătenilor este în lucru"
        elif reason == "handler_context" and active == 1 and snapshot.has("ci_offset_placements"):
            reason = "Felinarele sunt la locul lor. Următoarea acțiune este în lucru"
        elif reason == "unbound_sys" and snapshot.operand == 24 and snapshot.has("whales"):
            reason = "Balenele au pornit. Poziționarea băiatului pe țărm este în lucru"
        elif reason == "handler_context" or reason == "loop_context" or reason == "reference_index":
            reason = "Următoarea condiție din scenariu este în lucru"
        elif reason == "companion_strength_draw_unverified":
            reason = "Valoarea inițială a forței creaturii este în lucru"
        elif reason == "placed_action_context":
            reason = "Următoarea acțiune cerută de scenariu este în lucru"
        elif reason == "unbound_sys" and active == 1 and snapshot.operand == 216:
            reason = "Următoarea comandă de poziționare a creaturii este în lucru"
        elif reason == "unbound_sys" and snapshot.operand == 278 and active == 0:
            reason = "Următoarea comandă după plecarea săteanului este în lucru"
        elif reason == "widescreen_clock_required":
            reason = "S-au încheiat intervalele de test pentru tranziția de imagine"
        elif not reason:
            reason = "Script încheiat"
        if reset and reply.get("upgraded", false):
            tell("Scenă actualizată   ·   F5 pentru noua salvare   ·   PC %d" % snapshot.pc)
        else:
            tell("%s   ·   Script %d, PC %d" % [reason, snapshot.script, snapshot.pc], true)


func shape(parent: Node3D, geometry: Mesh, point: Vector3, color: Color) -> MeshInstance3D:
    var node := MeshInstance3D.new()
    var paint := StandardMaterial3D.new()
    paint.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
    paint.albedo_color = color
    node.material_override = paint
    node.mesh = geometry
    node.position = point
    parent.add_child(node)
    return node


func ring(parent: Node3D, radius_outer: float, y: float, color: Color) -> MeshInstance3D:
    var geometry := TorusMesh.new()
    geometry.rings = 32
    geometry.ring_segments = 8
    geometry.inner_radius = radius_outer * 0.84
    geometry.outer_radius = radius_outer
    return shape(parent, geometry, Vector3.UP * y, color)


func marker(key: String, kind: int, selectable: bool) -> Node3D:
    # These are original editor glyphs, not imported models.
    var node := Node3D.new()
    session_root.add_child(node)
    locations[key] = node
    if key == "beacon":
        ring(node, 3.0, 0.38, BLUE)
        var step := shape(node, CylinderMesh.new(), Vector3.UP*0.52, Color("1f4153"))
        step.scale = Vector3(3.2,0.52,3.2)
        var spine := shape(node, CylinderMesh.new(), Vector3.UP*1.6, Color("e2cab1"))
        spine.scale = Vector3(1.05,1.3,1.05)
        var jewel := shape(node, BoxMesh.new(), Vector3.UP*3.35, BLUE)
        jewel.rotation_degrees = Vector3(45,28,45)
        jewel.scale = Vector3.ONE*1.55
        node.set_meta("jewel",jewel)
        var halo := ring(node,2.1,3.35,MINT)
        halo.rotation.z = PI*0.23
        node.set_meta("halo",halo)
    elif key.begins_with("whale-"):
        # A provisional marine silhouette, separate from the imported
        # tracks. Its local +Z follows the sampled tangent.
        var back := shape(node,SphereMesh.new(),Vector3(0,0.12,0.6),Color("375579"))
        back.scale = Vector3(3.2,2.4,8.0)
        var belly := shape(node,SphereMesh.new(),Vector3(0,-0.22,1.1),Color("acd5db"))
        belly.scale = Vector3(3.32,1.64,7.36)
        var fin := shape(node,PrismMesh.new(),Vector3(0,1.25,-0.76),Color("293f60"))
        fin.rotation_degrees = Vector3(-24,90,0)
        fin.scale = Vector3(1.63,1.36,0.28)
        var tail := shape(node,SphereMesh.new(),Vector3(0,0.29,-3.3),Color("375579"))
        tail.scale = Vector3(1.25,1.28,4.0)
        tail.rotation.x = 0.21
        for side in [-1,1]:
            var fluke := shape(node,SphereMesh.new(),Vector3(side*0.94,0.7,-5.1),Color("293f60"))
            fluke.scale = Vector3(2.62,0.42,1.28)
            fluke.rotation.y = side*0.43
            var front := shape(node,SphereMesh.new(),Vector3(side*1.72,0.05,0.9),Color("293f60"))
            front.rotation.y = side*0.56
            front.scale = Vector3(2.55,0.63,1.15)
        for part in node.get_children():
            part.layers = 2
            part.material_override.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL
            part.material_override.roughness = 0.7
    elif key.begins_with("pier-"):
        ring(node,5.1,0.27,BLUE)
        for i in 9:
            var plank := shape(node,BoxMesh.new(),Vector3(0,0.93,i-4), Color("d39756") if i%2 else Color("ebbe7c"))
            plank.scale = Vector3(3.2,0.34,0.9)
        for side in [-1,1]:
            for end in [-1,1]:
                var post := shape(node,CylinderMesh.new(),Vector3(1.62*side,0.87,3.8*end),Color("674336"))
                post.scale = Vector3(0.33,1.05,0.33)
                ring(post,0.61,0.78,MINT)
    elif key.begins_with("building-"):
        var accent := GOLD if kind == 87 else MINT
        ring(node,4.6,0.45,accent)
        if kind == 1:
            var court := shape(node,CylinderMesh.new(),Vector3.UP*0.52,Color("487569"))
            court.scale = Vector3(4.2,0.48,3.5)
            for i in 3:
                ring(node,3.5+i*0.47,1.0+i*0.65,Color("f1ddb8") if i%2 else Color("a96750"))
            ring(node,1.35,1.03,accent)
        else:
            var floor_size := 4.7 if kind == 0 else 4.0
            var base := shape(node,BoxMesh.new(),Vector3.UP*1.6,Color("f1ddb8"))
            base.scale = Vector3(floor_size,3.0,3.6)
            var top := shape(node,PrismMesh.new(),Vector3.UP*4,Color("a9523a") if kind != 87 else Color("845631"))
            top.scale = Vector3(floor_size+1.6,2.1,4.7)
            for side in [-1,1]:
                var door := shape(node,BoxMesh.new(),Vector3(0,1.5,side*1.83),Color("2a4252"))
                door.scale = Vector3(2.6 if kind == 87 else 1.4,2.7,0.14)
            if kind == 0:
                var tier := shape(node,PrismMesh.new(),Vector3.UP*5.2,Color("563e40"))
                tier.scale = Vector3(4.9,1.9,3.8)
    elif key.begins_with("lantern-"):
        # CI 8/7. This editor symbol identifies a script placement, with no
        # light or physics inferred from the three configuration commands.
        var cast_iron := Color("24404b")
        var bronze := Color("c57939")
        var footing := shape(node,CylinderMesh.new(),Vector3.UP*0.24,cast_iron)
        footing.scale = Vector3(1.0,0.28,1.0)
        var pole := shape(node,CylinderMesh.new(),Vector3.UP*1.72,cast_iron)
        pole.scale = Vector3(0.19,1.34,0.19)
        for y in [0.55,2.50,2.95,4.32]:
            var collar := shape(node,CylinderMesh.new(),Vector3.UP*y,bronze)
            collar.scale = Vector3.ONE*(0.39 if y < 2.9 else 0.87)
            collar.scale.y = 0.09
        var glass_mesh := CylinderMesh.new()
        glass_mesh.radial_segments = 6
        glass_mesh.top_radius = 0.78
        glass_mesh.bottom_radius = 0.54
        var pane := shape(node,glass_mesh,Vector3.UP*3.64,Color("ffeaad"))
        pane.scale.y = 0.66
        for j in 6:
            var edge := Vector3.BACK.rotated(Vector3.UP, j*TAU/6.0)
            var strut := shape(node,CylinderMesh.new(),Vector3.UP*3.64+edge*0.66,cast_iron)
            strut.scale = Vector3(0.065,0.71,0.065)
            strut.quaternion = Quaternion(Vector3.UP,(Vector3.UP+edge*0.18).normalized())
        var cap := CylinderMesh.new()
        cap.top_radius = 0.11
        cap.bottom_radius = 1.04
        cap.radial_segments = 6
        cap.height = 0.71
        shape(node,cap,Vector3.UP*4.74,cast_iron)
        var finial := shape(node,SphereMesh.new(),Vector3.UP*5.16,bronze)
        finial.scale = Vector3.ONE*0.38
    elif key.begins_with("feature-"):
        # A compass points along the requested rotation. Anchor the
        # HUD at the surface even if the script moves the object below.
        ring(node,3.8,0.5,BLUE)
        var shaft := shape(node,BoxMesh.new(),Vector3.UP*1.1,Color("224860"))
        shaft.scale = Vector3(1.0,0.55,3.3)
        var tip := shape(node,PrismMesh.new(),Vector3(0,1.1,2.1),GOLD)
        tip.scale = Vector3(2.8,2.2,0.6)
        tip.rotation.x = PI/2.0
    elif key.begins_with("home-"):
        ring(node,3.8,0.5,MINT)
        var house := shape(node,BoxMesh.new(),Vector3.UP*1.6,Color("ffe1a0"))
        house.scale = Vector3(3.6,2.9,3.2)
        var roof := shape(node,PrismMesh.new(),Vector3.UP*3.85,CORAL)
        roof.scale = Vector3(4.5,2.1,4.0)
        for side in [-1,1]:
            var door := shape(node,BoxMesh.new(),Vector3(0,1.15,side*1.61),Color("274252"))
            door.scale = Vector3(1.35,2.25,0.13)
    elif key.begins_with("town-"):
        ring(node, 3.2, 0.4, GOLD)
        var staff := shape(node, CylinderMesh.new(), Vector3.UP*2.7, Color("633729"))
        staff.scale = Vector3(0.23,2.7,0.23)
        var banner := shape(node, BoxMesh.new(), Vector3(1.38,4.35,0), CORAL)
        banner.scale = Vector3(2.7,1.8,0.14)
        var crest := shape(node, BoxMesh.new(), Vector3(1.38,4.35,0), GOLD)
        crest.scale = Vector3(0.81,0.81,0.2)
        crest.rotation.z = PI/4
    elif kind == 48:
        var stem := CylinderMesh.new()
        stem.height = 1.65
        stem.top_radius = 0.09
        stem.bottom_radius = 0.14
        shape(node, stem, Vector3.UP * 0.825, Color("226342"))
        for i in 6:
            var offset := Vector3.RIGHT.rotated(Vector3.UP, PI*i/3)
            var petal := shape(node, SphereMesh.new(), Vector3.UP * 1.7 + offset * 0.72, Color("fff4db"))
            petal.scale = Vector3(1.65, 0.55, 0.94)
            petal.rotation.y = PI*i/3
        shape(node, SphereMesh.new(), Vector3.UP * 1.94, Color("fdaa37"))
    elif key == "named" or key.begins_with("placed-"):
        var hue := GOLD if key == "named" else MINT
        ring(node, 3.2, 0.35, hue)
        var core := shape(node, SphereMesh.new(), Vector3.UP*2.7, hue)
        core.scale = Vector3.ONE*2.1
        node.set_meta("core",core)
        # A scale for the value written by the script. Keep the two
        # existing creature markers and their own state independent.
        for i in 2:
            var x := 1.6 if i else -1.6
            var side := shape(node, BoxMesh.new(), Vector3(x,4.6,0), BLUE if i else CORAL)
            side.scale = Vector3(3.2,0.28,0.4)
        var pin := shape(node, BoxMesh.new(), Vector3.UP*4.6, Color.WHITE)
        pin.scale = Vector3(0.25,1.05,0.6)
        node.set_meta("pin", pin)
    elif kind == 47:
        var color := CORAL if key == "player" else BLUE
        ring(node, 3.2, 0.35, color)
        var token := shape(node, PrismMesh.new(), Vector3.UP*2.7, color)
        token.scale = Vector3(2.4, 3, 2.4)
    elif selectable:
        ring(node, 2.9, 0.45, Color("153234"))
        ring(node, 2.55, 0.75, MINT)
        var crystal := shape(node, BoxMesh.new(), Vector3.UP * 2.65, GOLD)
        crystal.rotation_degrees = Vector3(45, 28, 45)
        crystal.scale = Vector3.ONE * 1.8
    else:
        ring(node, 1.8, 0.27, Color("96a79e"))
    return node


func sync_world(residents: Array) -> void:
    var visible_ids := {}
    targets.clear()
    villagers.clear()
    for item in snapshot.objects + snapshot.companions:
        var companion: bool = item.has("role")
        var kind := 47 if companion else int(item.type)
        var key := str(item.role) if companion else "object-%d" % item.id
        if key == "placed":
            key = "placed-%d" % item.id
        var selectable: bool = item.get("selectable", false)
        var node: Node3D = locations.get(key)
        if not node:
            node = marker(key, kind, selectable)
        var p: Array = item.position
        var point := Vector3(p[0], p[1], p[2])
        node.position = point
        if key == "named" or key.begins_with("placed-"):
            var pin: Node3D = node.get_meta("pin")
            pin.position.x = 3.2 * float(item.alignment)
            node.set_meta("alignment", float(item.alignment))
            if item.has("script_scale"):
                node.set_meta("script_scale",float(item.script_scale))
                var core: Node3D = node.get_meta("core")
                core.scale = Vector3.ONE * (2.1 * float(item.script_scale))
            if item.has("strength"):
                node.set_meta("strength",float(item.strength))
            if item.has("action_ids"):
                node.set_meta("action_ids",item.action_ids.duplicate())
            if item.has("action_lists"):
                node.set_meta("action_lists",item.action_lists.duplicate(true))
                node.set_meta("resident_id",int(item.id))
                node.set_meta("name_id",int(item.name_id))
            if item.has("property20"):
                node.set_meta("property20",float(item.property20))
            if item.has("action_weight"):
                node.set_meta("action_weight",float(item.action_weight))
            if item.has("linked_to"):
                node.set_meta("linked_to",int(item.linked_to))
        # The 8/6 placement command has a zero *requested* Y. Ground its
        # presentation only, keeping the script coordinates unchanged.
        if kind == 8 and item.subtype == 6 and point.y == 0:
            var hit := hit_map.intersect_ray(point + Vector3.UP * 256, Vector3.DOWN)
            if not hit.is_empty():
                node.position = hit.position
        node.set_meta("pick", int(item.id) if selectable else 0)
        if selectable and snapshot.has("goal") and snapshot.goal.picks.has(item.id) and not node.has_meta("collected"):
            # Rebuild the permanent mark even on reload, independently of
            # the transient CHL effect that must not replay.
            node.set_meta("collected", ring(node, 3.65, 1.15, GOLD))
        visible_ids[key] = true
        if selectable or kind in [47, 48]:
            targets.append(key)
    if snapshot.has("beacon") and snapshot.beacon.ready:
        var authored: Dictionary = snapshot.beacon
        var beacon: Node3D = locations.get("beacon")
        if not beacon:
            beacon = marker("beacon",0,true)
        var at: Array = authored.position
        beacon.position = Vector3(at[0],at[1],at[2])
        beacon.set_meta("pick",int(authored.id))
        var jewel: MeshInstance3D = beacon.get_meta("jewel")
        var halo: Node3D = beacon.get_meta("halo")
        halo.visible = authored.lit
        jewel.material_override.albedo_color = MINT if authored.lit else BLUE
        if snapshot.has("goal") and snapshot.goal.picks.has(authored.id) and not beacon.has_meta("collected"):
            beacon.set_meta("collected",ring(beacon,3.65,1.15,GOLD))
        visible_ids["beacon"] = true
        targets.append("beacon")
    # A town anchor is an X/Z request. Only the flag needs a terrain height.
    for town in snapshot.get("created_towns", []):
        var key := "town-%d" % town.id
        var hit := hit_map.intersect_ray(Vector3(town.xz[0],256,town.xz[1]), Vector3.DOWN)
        if hit.is_empty():
            continue
        var node: Node3D = locations.get(key)
        if not node:
            node = marker(key, 0, false)
            node.set_meta("pick", 0)
            node.set_meta("town", int(town.id))
        node.position = hit.position
        visible_ids[key] = true
        targets.append(key)
    # Keep the existing creature and flag order. The home has its own
    # ground projection. A script Y of zero is not its displayed height.
    for item in snapshot.companions:
        if not item.has("home_position"):
            continue
        var home: Array = item.home_position
        var hit := hit_map.intersect_ray(Vector3(home[0],256,home[2]), Vector3.DOWN)
        if hit.is_empty():
            continue
        var key := "home-%d" % item.id
        var node: Node3D = locations.get(key)
        if not node:
            node = marker(key,0,false)
            node.set_meta("pick",0)
            node.set_meta("owner_id",int(item.id))
        node.position = hit.position
        node.set_meta("distance_from_home",int(item.get("distance_from_home",0)))
        visible_ids[key] = true
        targets.append(key)
    if snapshot.has("feature"):
        var feature: Dictionary = snapshot.feature
        var key := "feature-%d" % feature.id
        var node: Node3D = locations.get(key)
        if not node:
            node = marker(key,0,false)
            node.set_meta("pick",0)
        var p: Array = feature.position
        node.set_meta("script_point", Vector3(p[0],p[1],p[2]))
        node.position = Vector3(p[0],p[1]-feature.offset,p[2])
        node.rotation.y = float(feature.angle)
        node.scale = Vector3.ONE*float(feature.scale)
        visible_ids[key] = true
        targets.append(key)
    for item in snapshot.get("ci_piers",[]) + snapshot.get("ci_buildings",[]):
        var pier: bool = not item.has("type")
        var key := ("pier-" if pier else "building-") + str(int(item.id))
        var node: Node3D = locations.get(key)
        if not node:
            node = marker(key,int(item.subtype),false)
            node.set_meta("pick",0)
        var p: Array = item.position
        var anchor := Vector3(p[0],p[1],p[2])
        node.set_meta("logical_position",anchor)
        # Foundations and the six pier anchors can sit below the visible
        # terrain. Project only the inspection glyph onto the rendered mesh.
        var top := hit_map.intersect_ray(anchor+Vector3.UP*256,Vector3.DOWN)
        if not top.is_empty():
            anchor.y = maxf(anchor.y,top.position.y)
        node.position = anchor
        node.rotation.y = float(item.get("angle",0))
        node.set_meta("structure",item)
        visible_ids[key] = true
        targets.append(key)
    for item in snapshot.get("created_abodes",[]) + snapshot.get("linked_abodes",[]):
        var key := "building-%d" % int(item.id)
        var node: Node3D = locations.get(key)
        if not node:
            node = marker(key,int(item.subtype),false)
            node.set_meta("pick",0)
        # The creation call establishes XZ. Until the foundation height
        # is known, display its symbol directly on the rendered terrain.
        var anchor: Vector3
        if item.has("position"):
            anchor = Vector3(item.position[0],item.position[1],item.position[2])
            node.set_meta("logical_position",anchor)
        else:
            anchor = Vector3(item.xz[0],0,item.xz[1])
        var hit := hit_map.intersect_ray(anchor+Vector3.UP*512,Vector3.DOWN)
        if not hit.is_empty():
            anchor.y = maxf(anchor.y,hit.position.y)
        node.position = anchor
        node.set_meta("abode",item)
        # A town flag and the new building may share the same XZ.
        # Raise only the flag above the roof so either remains clickable.
        var flag: Node3D = locations.get("town-%d" % int(item.town_id))
        if flag and Vector2(anchor.x-flag.position.x,anchor.z-flag.position.z).length() < 3.2:
            flag.position.y = maxf(flag.position.y,anchor.y+5.2)
        visible_ids[key] = true
        targets.append(key)
    for item in snapshot.get("ci_offset_placements",[]):
        if item.type != 8 or item.subtype != 7:
            continue
        var key := "lantern-%d" % int(item.id)
        var node: Node3D = locations.get(key)
        if not node:
            node = marker(key,7,false)
            node.set_meta("pick",0)
        var pos: Array = item.position
        node.position = Vector3(pos[0],pos[1],pos[2])
        node.set_meta("lantern",item)
        visible_ids[key] = true
        targets.append(key)
    var bearings := {}
    for event in snapshot.get("resident_focus", []):
        bearings[int(event[2])] = event
    var gestures := {}
    for event in snapshot.get("resident_animations", []):
        gestures[int(event[2])] = event
    var actions := {}
    for route in snapshot.get("resident_routes", []):
        actions[int(route[1])] = int(route[2])
    for item in residents:
        var key := "resident-%d" % item.id
        var node: Resident = locations.get(key)
        if not node:
            node = Resident.new()
            node.build(int(item.id))
            session_root.add_child(node)
            locations[key] = node
        var at: Array = item.position
        var face: Array = bearings.get(int(item.id), [])
        if not face.is_empty() and face[0] < item.get("restarted_at",0):
            face = []
        var rig: Dictionary = resident_models.get(int(item.subtype),{}) if item.has("rig") else {}
        node.use_model(rig,item.get("scale",1.0))
        node.present(Vector3(at[0], at[1], at[2]), item.moving, item.walk, face, hit_map,
                int(actions.get(int(item.id), 427)))
        var gesture: Array = gestures.get(int(item.id), [])
        if not gesture.is_empty() and gesture[0] < item.get("restarted_at",0):
            gesture = []
        node.set_gesture(gesture,snapshot.turns)
        visible_ids[key] = true
        villagers.append(key)
        targets.append(key)
    for whale in snapshot.get("whales",[]):
        if not whale.get("moving") or not whale.has("position"):
            continue
        var key := "whale-%d" % whale.track
        var node: Node3D = locations.get(key)
        if not node:
            node = marker(key,0,false)
            node.set_meta("pick",0)
            node.set_meta("track",int(whale.track))
        var p: Array = whale.position
        node.position = Vector3(p[0],p[1],p[2])
        node.rotation.y = atan2(whale.direction[0],whale.direction[1])
        visible_ids[key] = true
        targets.append(key)
    for key in locations.keys():
        if not visible_ids.has(key):
            locations[key].queue_free()
            locations.erase(key)
    sea.set_shader_parameter("seconds",snapshot.turns*DISPATCH_SECONDS)
    for pair in [["first","whale-21"],["second","whale-20"],["swimmer","resident-55"]]:
        var target: Node3D = locations.get(pair[1])
        var pos := Vector2(-8000,-8000)
        if target and (pair[0] != "swimmer" or snapshot.has("shore_camera")):
            pos = Vector2(target.position.x,target.position.z)
        sea.set_shader_parameter(pair[0],pos)
    if not follow.is_empty():
        if villagers.has(follow):
            pivot = portrait_point(locations[follow])
            update_camera()
        else:
            follow = ""
    elif highlight_key.begins_with("whale-") and locations.has(highlight_key):
        pivot = locations[highlight_key].position + Vector3.UP
        update_camera()
    focus_index = targets.find(highlight_key)


func reset_view(top: bool) -> void:
    stop_flight()
    follow = ""
    highlight_key = ""
    super.reset_view(top)
    point_hint()


func follow_next() -> void:
    if not villagers.is_empty():
        cycle_back_to(villagers[(villagers.find(follow)+1) % villagers.size()])


func visit_beacon() -> void:
    if targets.has("beacon"):
        cycle_back_to("beacon")


func visit_whale() -> void:
    if targets.has("whale-21"):
        cycle_back_to("whale-20" if highlight_key == "whale-21" and targets.has("whale-20") else "whale-21")


func stop_flight() -> void:
    watching_flight = false
    update_bands()
    camera.fov = FREE_FOV
    previous_pose = []
    if menu:
        menu.set_item_checked(6, false)


func toggle_flight() -> void:
    if not snapshot.has("camera_pose"):
        return
    if watching_flight:
        stop_flight()
        tell("Cameră liberă   ·   C pentru zbor")
    else:
        follow = ""
        highlight_key = ""
        watching_flight = true
        update_bands()
        menu.set_item_checked(6, true)
        show_flight()
        tell("Camera scenariului   ·   Spațiu pentru rulare   ·   C pentru cameră liberă")
    point_hint()


func shot_point(axis: int) -> Vector3:
    var at: Array = snapshot.camera_pose[axis]
    var point := Vector3(at[0],at[1],at[2])
    # Interpolate for display only. Pausing and manual steps show the
    # exact pose recorded at the current script boundary.
    if not running or previous_pose.is_empty():
        return point
    var prior: Array = previous_pose[axis]
    return Vector3(prior[0],prior[1],prior[2]).lerp(point, clampf(pending_time/DISPATCH_SECONDS, 0, 1))


func show_flight() -> void:
    var eye := shot_point(0)
    var target := shot_point(1)
    var offset := eye-target
    if offset.length_squared() < 0.000001 or offset.cross(Vector3.UP).length_squared() < 0.000001:
        stop_flight()
        return
    # Leave headroom for the toolbar without changing the scripted poses.
    var tracking := false
    if snapshot.has("camera_follow"):
        var cut: Array = snapshot.camera_follow
        tracking = snapshot.turns > cut[1] and (not cut[2] or snapshot.turns <= cut[2])
    camera.fov = FOLLOW_FOV if tracking else SCENE_FOV
    camera.look_at_from_position(eye, target, Vector3.UP)
    # Continue manual orbit from this view when the user takes control.
    pivot = target
    angle = atan2(offset.x,offset.z)
    pitch = asin(clampf(offset.y/offset.length(),-1,1))
    var size := get_viewport().get_visible_rect().size
    zoom = offset.length()*minf(1, size.x/maxf(size.y,1))/(radius*2.55)


func point_hint() -> void:
    if not locations.has(highlight_key):
        help.text = "Trage pentru rotire    ·    Rotiță pentru zoom    ·    Shift + tragere pentru deplasare    ·    R pentru hartă"
    else:
        var point: Vector3 = locations[highlight_key].position
        help.text = "Editor   X %d   Z %d   ·   Altitudine %.2f   ·   R pentru hartă" % [
            floori(point.x / 10.0) * 10, floori(point.z / 10.0) * 10, point.y]
    if not villagers.is_empty():
        var info := "V pentru săteni"
        if not follow.is_empty():
            var seen: Resident = locations[follow]
            var motion := "în mers" if seen.walking else "oprit"
            if seen.get_meta("resident") == 55 and snapshot.has("shore_camera"):
                motion = "înoată"
            info = "Sătean %d · %s" % [seen.get_meta("resident"), motion]
            if seen.facing:
                info += " · spre %d" % seen.facing
            info += " · V următorul"
        help.text = info + "   ·   " + help.text
    if snapshot.has("camera_pose"):
        help.text = ("C cameră liberă" if watching_flight else "C zbor") + "   ·   " + help.text
    if targets.has("beacon"):
        help.text = "B pentru reper   ·   " + help.text
    if targets.has("whale-21"):
        help.text = "M balene   ·   " + help.text
    help.tooltip_text = help.text


func portrait_point(node: Node3D) -> Vector3:
    if node.get_meta("resident",0) == 55 and snapshot.has("shore_camera"):
        return node.position + Vector3.UP*0.15
    return node.position + Vector3.UP


func cycle() -> void:
    if targets.is_empty():
        return
    stop_flight()
    focus_index = (focus_index + 1) % targets.size()
    highlight_key = targets[focus_index]
    var node: Node3D = locations[highlight_key]
    if follow.is_empty() and villagers.has(highlight_key):
        angle = -2.1
    follow = highlight_key if villagers.has(highlight_key) else ""
    point_hint()
    pivot = portrait_point(node)
    zoom = clampf((65.0 if follow.is_empty() else 9.0) / (2.55 * radius), 0.001, 1)
    pitch = 0.77 if follow.is_empty() else 0.54
    if node.has_meta("lantern"):
        pivot = node.position + Vector3.UP*2.7
        pitch = 0.41
        zoom = clampf(21.0/(2.55*radius),0.001,1.0)
    if node.has_meta("track"):
        pitch = 0.43
        zoom = clampf(24.0/(2.55*radius),0.001,1.0)
    if node.get_meta("resident",0) == 55 and snapshot.has("shore_camera"):
        pitch = 0.28
        zoom = clampf(4.0/(2.55*radius),0.001,1.0)
    update_camera()
    if not follow.is_empty():
        tell("Urmărești săteanul %d   ·   Shift + tragere pentru cameră liberă" % node.get_meta("resident"))
    elif highlight_key == "beacon":
        tell("Reper aprins   ·   Tab pentru următorul obiect" if snapshot.beacon.lit else "Reperul hărții   ·   Click pentru a-l aprinde")
    elif node.has_meta("track"):
        tell("Balenă   ·   Traseul %d   ·   M pentru cealaltă   ·   R pentru hartă" % node.get_meta("track"))
    elif active == 0:
        var hint := "Deja ales   ·   Tab pentru următorul obiect" if node.has_meta("collected") else "Click pe simbolul auriu pentru a trimite selecția"
        tell("Obiect %d   ·   %s" % [node.get_meta("pick"), hint])
    elif node.has_meta("lantern"):
        var item: Dictionary = node.get_meta("lantern")
        tell("Felinar %d   ·   Tip 8/7   ·   Altitudine %.2f   ·   Marcaj de atelier" % [item.id, item.position[1]])
    elif node.has_meta("abode"):
        var item: Dictionary = node.get_meta("abode")
        var line := "Clădire %d   ·   Localitate %d   ·   Tip %d/%d   ·   Stare %.0f%%" % [
            item.id,item.town_id,item.type,item.subtype,100.0*item.health]
        if item.has("original_town_id"):
            line += "   ·   Inițial %d" % item.original_town_id
        var orders: Array = snapshot.get("ci_site_actions",[])
        for action in orders:
            if action.target == item.id and action.action == 248:
                line += "   ·   Lemn cerut de la %d" % action.actor
            if action.target == item.id and action.action == 163:
                line += "   ·   Acțiune 163 la %d" % action.actor
                if action.has("completed") and not action.completed:
                    line += " (în curs)"
        tell(line)
    elif node.has_meta("structure"):
        var item: Dictionary = node.get_meta("structure")
        var label: String = {73:"Ponton",1:"Stadion",0:"Dojo",87:"Depozit"}.get(int(item.subtype),"Clădire")
        var line := "%s %d   ·   Tip %d/%d" % [label,item.id,item.get("type",3),item.subtype]
        if item.indestructible:
            line += "   ·   Indestructibil"
        if item.fireproof:
            line += "   ·   Nu se aprinde"
        if item.get("no_burn_damage",false):
            line += "   ·   Fără daune de foc"
        tell(line)
    elif node.has_meta("script_point"):
        var feature: Dictionary = snapshot.feature
        tell("Obiect %d   ·   Tip 3/%d   ·   %.0f°   ·   Scară %.2f   ·   Altitudine %.2f (%+.0f)" % [
            feature.id, feature.subtype, rad_to_deg(feature.angle), feature.scale, feature.position[1], feature.offset])
    elif node.has_meta("owner_id"):
        var home_title := "Casa creaturii %d" % node.get_meta("owner_id")
        if node.get_meta("distance_from_home") > 0:
            home_title += "   ·   Distanță stabilită de scenariu %d" % node.get_meta("distance_from_home")
        tell(home_title)
    elif node.has_meta("town"):
        tell("Localitatea %d   ·   Steagul indică poziția cerută de script" % node.get_meta("town"))
    elif node.has_meta("alignment"):
        var title := "Creatură"
        if node.has_meta("resident_id"):
            title += " %d" % node.get_meta("resident_id")
        var line := title + "   ·   Aliniere %+.2f" % node.get_meta("alignment")
        if node.has_meta("script_scale"):
            line += "   ·   Scară %.2f" % node.get_meta("script_scale")
        if node.has_meta("strength"):
            line += "   ·   Forță %.2f" % node.get_meta("strength")
        if node.has_meta("action_ids"):
            line += "   ·   %d acțiuni înscrise" % node.get_meta("action_ids").size()
        if node.has_meta("action_lists"):
            var groups: Array = node.get_meta("action_lists")
            line += "   ·   %d acțiuni înscrise" % (groups[0].size()+groups[1].size())
            if node.has_meta("property20") and node.has_meta("action_weight"):
                line = title + "   ·   Scară %.2f   ·   Câmp 20  %.2f   ·   %d acțiuni × %.0f" % [
                    node.get_meta("script_scale"), node.get_meta("property20"),
                    groups[0].size()+groups[1].size(), node.get_meta("action_weight")]
            if node.has_meta("linked_to"):
                line += "   ·   Legată de %d" % node.get_meta("linked_to")
        for action in snapshot.get("ci_site_actions",[]):
            if action.actor == node.get_meta("resident_id",0):
                if action.action == 248:
                    line = title + "   ·   Cerere de lemn pentru șantierul %d   ·   Pasul %d" % [action.target,action.started]
                elif action.action == 75:
                    line = title + "   ·   Scărpinat   ·   Pasul %d" % action.started
                elif action.action == 163:
                    line = title + "   ·   Acțiunea 163 la șantierul %d   ·   Pasul %d" % [action.target,action.started]
        tell(line)
    elif highlight_key.begins_with("object-"):
        tell("Floare creată de script   ·   %d din %d" % [focus_index+1, snapshot.objects.size()])
    else:
        tell("Poziția creaturii principale" if highlight_key == "player" else "Poziția celei de-a doua creaturi")


func pulse(node: Node3D, parameter: float) -> void:
    # Only a new SYS53 animates the targeted instance. Replay stays silent.
    var band := ring(node, 1.6, 1.0, GOLD)
    var motion := create_tween().bind_node(band)
    motion.tween_property(band, "scale", Vector3.ONE * (3.0+parameter), 0.42)
    motion.tween_callback(band.queue_free)
    effects_shown += 1


func voice_position(channel := 0) -> int:
    # One-based PCM cursor. Zero means the mixer has no active line.
    if pending_voices[channel]:
        return pending_voices[channel]
    var speaker := speakers[channel]
    if not is_instance_valid(speaker) or not speaker.playing:
        return 0
    var pcm: AudioStreamWAV = speaker.stream
    var current := 1 + floori(speaker.get_playback_position()*pcm.mix_rate)
    var previous := int(snapshot.extra_cursor if channel else snapshot.voice_cursor)
    return clampi(current,previous,pcm.data.size()/2)


func play_speech(row: Array, offset := 0, continuation := false) -> void:
    # Speech is a non-spatial voice. Only a new VM request can start it.
    if active != 0 or row.size() != 5 or row[3] != 7 or int(row[4]) < 57 or int(row[4]) > 68:
        return
    var path := folder.path_join("audio/speech/7-%d.wav" % int(row[4]))
    if not FileAccess.file_exists(path):
        return
    var pcm: AudioStreamWAV = preload("res://music.gd").wave(path)
    if not pcm:
        return
    var line := AudioStreamPlayer.new()
    var channel := int(int(row[4]) in [59,62])
    # Reserve headroom for the pair which can play concurrently.
    if (snapshot.has("extra_cursor") and int(row[4]) in [59,60]) or (
            int(row[4]) in [61,62] and FileAccess.file_exists(folder.path_join("audio/speech/7-62.wav"))):
        line.volume_linear = 0.5
    line.stream = pcm
    line.bus = speech_bus
    add_child(line)
    active_audio.append(line)
    speakers[channel] = line
    line.finished.connect(func():
        if speakers[channel] == line:
            speakers[channel] = null
        active_audio.erase(line)
        line.queue_free())
    line.play(float(offset)/pcm.mix_rate)
    if not continuation:
        speech_started += 1


func play_sound(row: Array) -> void:
    # Optional local PCM bindings are presentation only. CHL supplies no path.
    var cue := int(row[2])
    if cue in [101,152]:
        # Non-spatial post-movie cues have dedicated pause and resume handling.
        return
    var path := folder.path_join("audio").path_join("%d.wav" % cue)
    if not FileAccess.file_exists(path):
        return
    var voice := preload("res://sounds.gd").new()
    add_child(voice)
    if not voice.prepare({"profile":"bw120", "sound_commands":[row]}, {cue:path}, &"Master"):
        voice.queue_free()
        return
    active_audio.append(voice)
    voice.voices[0].finished.connect(func():
        active_audio.erase(voice)
        voice.queue_free())
    voice.advance_to(int(row[0]))
    audio_started += 1


func pick(pos: Vector2) -> void:
    var best := INF
    var key := ""
    var origin := camera.project_ray_origin(pos)
    var ray := camera.project_ray_normal(pos)
    var terrain_hit := hit_map.intersect_ray(origin, ray)
    var bound := INF if terrain_hit.is_empty() else origin.distance_to(terrain_hit.position)
    for candidate in targets:
        var person := villagers.has(candidate)
        var center_point: Vector3 = locations[candidate].position + Vector3.UP * (1 if person else 2)
        var along := (center_point-origin).dot(ray)
        var tolerance := 0.55 if person else 2.7
        if along > 0 and along < best and along <= bound+tolerance and (origin+ray*along).distance_to(center_point) <= tolerance:
            best = along
            key = candidate
    if key.is_empty():
        super.pick(pos)
        tell(inspector.text)
        return
    focus_index = targets.find(key)
    highlight_key = key
    follow = ""
    point_hint()
    var chosen := int(locations[key].get_meta("pick"))
    if not chosen or snapshot.ended:
        cycle_back_to(key)
        return
    var old_clears: int = snapshot.clears
    var old_turn: int = snapshot.turns
    var tracking: bool = snapshot.has("goal") and not snapshot.goal.complete
    var already: bool = tracking and snapshot.goal.picks.has(float(chosen))
    running = false
    advance(chosen)
    if old_turn != snapshot.turns and not snapshot.ended:
        if key == "beacon":
            last_action = "Reper aprins. F5 pentru salvare."
        elif snapshot.clears > old_clears:
            last_action = "Scriptul a preluat selecția obiectului %d." % chosen
        elif tracking:
            last_action = "Obiectul %d a fost deja ales." % chosen if already else "Ai adăugat obiectul %d la obiectiv." % chosen
        else:
            last_action = "Obiectul %d nu a declanșat o acțiune la acest pas." % chosen
        tell(last_action)


func cycle_back_to(key: String) -> void:
    focus_index = targets.find(key) - 1
    cycle()


func _unhandled_input(event: InputEvent) -> void:
    if preparing or shutting_down or confirm.visible:
        return
    if movie.visible and (not event is InputEventKey or event.keycode not in [
            KEY_ESCAPE,KEY_SPACE,KEY_F5,KEY_F9,KEY_1,KEY_2,KEY_H]):
        return
    if event is InputEventKey and event.pressed and not event.echo:
        match event.keycode:
            KEY_ESCAPE: leave()
            KEY_F5: save()
            KEY_F9:
                if event.shift_pressed:
                    load_previous()
                else:
                    reload_game()
            KEY_1: switch_to(0)
            KEY_2: switch_to(1)
            KEY_SPACE: toggle()
            KEY_PERIOD: single()
            KEY_TAB: cycle()
            KEY_V: follow_next()
            KEY_B: visit_beacon()
            KEY_M: visit_whale()
            KEY_C: toggle_flight()
            KEY_R, KEY_HOME:
                if active >= 0:
                    reset_view(false)
            KEY_T:
                if active >= 0:
                    reset_view(true)
            KEY_H: hud.visible = not hud.visible
        return
    if active < 0:
        return
    if watching_flight and ((event is InputEventMouseMotion and event.button_mask) or
            (event is InputEventMouseButton and event.pressed)):
        stop_flight()
        point_hint()
    if event is InputEventMouseButton and event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
        zoom = clampf(zoom * (0.84 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0/0.84), 0.001, 4)
        update_camera()
        return
    if event is InputEventMouseMotion and event.button_mask and (
            event.shift_pressed or event.button_mask & (MOUSE_BUTTON_MASK_RIGHT | MOUSE_BUTTON_MASK_MIDDLE)):
        follow = ""
        if highlight_key.begins_with("whale-"):
            highlight_key = ""
        point_hint()
    camera_input(event)
