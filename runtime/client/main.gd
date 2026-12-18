@tool
extends Node3D
## Only the explicitly selected, SDK-exported directory is read. No resource packs.
const LIMIT := 1048576
var caption: Label

func _ready() -> void:
    var args := OS.get_cmdline_user_args()
    if not Engine.is_editor_hint() and args.size() and args[0] == "--hand-preview":
        var hand := preload("res://free_hand.gd").new()
        add_child(hand)
        hand.start.call_deferred(args)
        return
    if not Engine.is_editor_hint() and args.size() and args[0] == "--play":
        var client := preload("res://play.gd").new()
        add_child(client)
        client.launch.call_deferred(args)
        return
    if not Engine.is_editor_hint() and args.size() and args[0] == "--detail-preview":
        var detail := preload("res://detail.gd").new()
        add_child(detail)
        detail.start.call_deferred(args)
        return
    if not Engine.is_editor_hint() and args.size() and args[0] == "--sound-preview":
        var sounds := preload("res://sounds.gd").new()
        add_child(sounds)
        sounds.start.call_deferred(args)
        return
    if not Engine.is_editor_hint() and args.size() and args[0] == "--music-preview":
        var music := preload("res://music.gd").new()
        add_child(music)
        music.start.call_deferred(args)
        return
    if args.size() >= 3 and args[0] == "--terrain" and not Engine.is_editor_hint():
        var viewer := preload("res://landscape.gd").new()
        add_child(viewer)
        viewer.start.call_deferred(args[1], args[2], args.has("--verify"))
        return
    if args.size() < 3 or args[0] != "--session":
        if not Engine.is_editor_hint():
            print("Usage: -- --session DIRECTORY INPUT [--measure]")
            get_tree().quit(2)
        return
    run.call_deferred(args)


func fail(reason: String) -> void:
    printerr("SESSION_ERROR ", reason)
    get_tree().quit(3)


func read_bytes(path: String, limit: int) -> PackedByteArray:
    var file := FileAccess.open(path, FileAccess.READ)
    if not file or file.get_length() > limit:
        return PackedByteArray()
    var size := file.get_length()
    var data := file.get_buffer(size)
    if data.size() != size or data.has(0):
        return PackedByteArray()
    return data


func original_mesh(data: PackedByteArray) -> ArrayMesh:
    # Same tightly packed POSITION subset as the SDK. No file or URL resolution.
    var obj = JSON.parse_string(data.get_string_from_utf8())
    if not obj is Dictionary or not obj.get("buffers") is Array or obj.buffers.size() != 1:
        return null
    if not obj.buffers[0] is Dictionary or not obj.buffers[0].get("uri") is String:
        return null
    var uri: String = obj.buffers[0].uri
    var prefix := "data:application/octet-stream;base64,"
    if not uri.begins_with(prefix):
        return null
    var raw := Marshalls.base64_to_raw(uri.substr(prefix.length()))
    if raw.is_empty() or raw.size() % 36 or raw.size() > 65535 * 12:
        return null
    var vertices := PackedVector3Array()
    for i in range(0, raw.size(), 12):
        var v := Vector3(raw.decode_float(i), raw.decode_float(i+4), raw.decode_float(i+8))
        if not v.is_finite() or maxf(absf(v.x), maxf(absf(v.y), absf(v.z))) > 1e6:
            return null
        vertices.push_back(v)
    var arrays := []
    arrays.resize(Mesh.ARRAY_MAX)
    arrays[Mesh.ARRAY_VERTEX] = vertices
    var mesh := ArrayMesh.new()
    mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
    return mesh


func display(mesh: ArrayMesh, profile: String, state: PackedStringArray) -> void:
    var model := MeshInstance3D.new()
    model.mesh = mesh
    var mat := StandardMaterial3D.new()
    mat.cull_mode = BaseMaterial3D.CULL_DISABLED
    mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
    mat.albedo_color = Color("24e3c2")
    model.material_override = mat
    var bounds := mesh.get_aabb()
    var scale_factor := 2.6 / maxf(0.001, bounds.get_longest_axis_size())
    model.scale = Vector3.ONE * scale_factor
    model.position = Vector3(1.7, 0, 0) - bounds.get_center() * scale_factor
    add_child(model)
    var camera := Camera3D.new()
    camera.projection = Camera3D.PROJECTION_ORTHOGONAL
    camera.size = 5.0
    camera.position.z = 5
    add_child(camera)
    camera.current = true
    var overlay := CanvasLayer.new()
    add_child(overlay)
    caption = Label.new()
    caption.position = Vector2(76, 80)
    caption.add_theme_font_size_override("font_size", 32)
    caption.text = "SDK  /  %s\n\nsample.counter    %s\nsample.reward     %s\ntick                       %s" % [
        profile, state[2], state[3], state[4]]
    overlay.add_child(caption)


func exchange(request: String) -> String:
    return ClassDB.class_call_static("SessionKernel", "exchange", request)


func run(args: PackedStringArray) -> void:
    var start := Time.get_ticks_usec()
    if not ClassDB.class_exists("SessionKernel"):
        fail("missing native extension")
        return
    var plan := read_bytes(args[1].path_join("runtime.plan"), 16384).get_string_from_ascii()
    var body := read_bytes(args[2], LIMIT).get_string_from_ascii()
    if not plan.begins_with("api 1\n") or not plan.ends_with("\n") or body.is_empty():
        fail("incomplete input")
        return
    var before := Time.get_ticks_usec()
    var answer := exchange(plan + body)
    var elapsed := Time.get_ticks_usec() - before
    if not answer.begins_with("save 1\n" + plan):
        fail(answer.strip_edges())
        return
    var world := answer.substr(7 + plan.length()).get_slice("\n", 0).split(" ")
    var bytes := read_bytes(args[1].path_join("model.gltf"), 4 * LIMIT)
    var hash_ctx := HashingContext.new()
    hash_ctx.start(HashingContext.HASH_SHA256)
    if bytes.is_empty() or hash_ctx.update(bytes) != OK or hash_ctx.finish().hex_encode() != plan.get_slice("\n", 2).get_slice(" ", 1):
        fail("geometry checksum")
        return
    var mesh := original_mesh(bytes)
    if not mesh or world.size() != 6:
        fail("invalid geometry or response")
        return
    var headless := DisplayServer.get_name() == "headless"
    if args.has("--measure") and not headless and not Engine.is_editor_hint():
        # A noninteractive desktop can clamp the presentation window. Render
        # the measured scene at full size and report the two sizes separately.
        var window := get_window()
        window.content_scale_size = Vector2i(1920, 1080)
        window.content_scale_mode = Window.CONTENT_SCALE_MODE_VIEWPORT
        window.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP
    var report := {"profile":plan.get_slice("\n", 1).get_slice(" ", 1),
                   "editor":Engine.is_editor_hint(), "headless":headless,
                   "version":Engine.get_version_info().string, "os":OS.get_name(),
                   "counter":int(world[2]), "reward":int(world[3]), "tick":int(world[4]),
                   "height":mesh.get_aabb().size.y, "exchange_us":elapsed,
                   "load_us":Time.get_ticks_usec() - start, "startup_us":start}
    display(mesh, report.profile, world)
    if not Engine.is_editor_hint():
        if args.has("--measure"):
            if headless:
                fail("rendering requires a display")
                return
            if not await measure(plan, answer, report):
                fail("display or state mismatch")
                return
        elif not headless:
            await RenderingServer.frame_post_draw
            await get_tree().create_timer(1.5).timeout
    print("OBSERVED ", JSON.stringify(report))
    print("STATE ", Marshalls.raw_to_base64(answer.to_ascii_buffer()))
    get_tree().quit(0)


func measure(plan: String, state: String, report: Dictionary) -> bool:
    var viewport := get_viewport()
    var rid := viewport.get_viewport_rid()
    RenderingServer.viewport_set_measure_render_time(rid, true)
    var durations := []
    var gpu := []
    var cpu := []
    var adapter := []
    var last := Time.get_ticks_usec()
    var request := plan + state + "commands\n"
    for i in 152:
        var begin := Time.get_ticks_usec()
        var copy := exchange(request)
        var elapsed := Time.get_ticks_usec() - begin
        if copy != state:
            printerr("MEASURE replay mismatch at sample ", i)
            return false
        await RenderingServer.frame_post_draw
        var now := Time.get_ticks_usec()
        if i >= 24:
            durations.append(now - last)
            adapter.append(elapsed)
            gpu.append(RenderingServer.viewport_get_measured_render_time_gpu(rid))
            cpu.append(RenderingServer.viewport_get_measured_render_time_cpu(rid))
        last = now
    var image := viewport.get_texture().get_image()
    var colored := 0
    for y in range(0, image.get_height(), 8):
        for x in range(0, image.get_width(), 8):
            var c := image.get_pixel(x, y)
            if c.g > 0.6 and c.b > 0.5 and c.r < 0.4:
                colored += 1
    var window_size := DisplayServer.window_get_size()
    report.merge({"frame_us":durations, "adapter_us":adapter, "render_gpu_ms":gpu, "render_cpu_ms":cpu,
                  "window_size":[window_size.x, window_size.y],
                  "gpu":RenderingServer.get_video_adapter_name(), "renderer":RenderingServer.get_current_rendering_method(),
                  "size":[image.get_width(), image.get_height()], "model_samples":colored,
                  "ram_bytes":OS.get_static_memory_usage(), "vram_bytes":RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED)})
    if colored == 0 or image.get_size() != Vector2i(1920, 1080):
        printerr("MEASURE window ", window_size, " image ", image.get_size(), " samples ", colored)
        return false
    return true
