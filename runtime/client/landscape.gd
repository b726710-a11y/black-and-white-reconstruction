extends Node3D
## Presentation only. Rendered and queried faces originate from one indexed surface.
const EDITIONS := ["bw120", "ci"]
const TITLE := ["Black & White 1.20", "Creature Isle"]
const Y_EPSILON := 0.00001
const PICK_EPSILON := 0.001
var folder: String
var active := -1
var camera := Camera3D.new()
var surface := MeshInstance3D.new()
var hit_map: TriangleMesh
var center: Vector3
var pivot: Vector3
var radius := 1.0
var zoom := 1.0
var pitch := 0.0
var angle := 0.0
var drag_distance := 0.0
var hud := CanvasLayer.new()
var status := Label.new()
var inspector := Label.new()
var help := Label.new()
var tabs: Array[Button] = []
var verifying := false
var last_report: Dictionary
var expected_mesh := ""


func start(path: String, profile: String, check: bool) -> void:
    folder = path
    verifying = check
    if DisplayServer.get_name() != "headless":
        var window := get_window()
        Engine.max_fps = 60
        window.title = "Black & White și Creature Isle · Teren 3D"
        # Wait for the initial size assigned by the window manager before fitting.
        await RenderingServer.frame_post_draw
        await get_tree().process_frame
        # A standalone viewer must fit the current usable area, including decorations.
        var usable := DisplayServer.screen_get_usable_rect()
        var available := (usable.size - Vector2i(32, 72)).max(Vector2i(320, 240))
        var fitted := window.size.min(available)
        if fitted != window.size:
            window.size = fitted
            window.position = usable.position + (usable.size - fitted) / 2
        if check and not await stable_viewport():
            stop("viewport did not settle")
            return
    add_child(surface)
    add_child(camera)
    camera.current = true
    camera.fov = 43
    camera.near = 0.25
    camera.far = 60000
    build_hud()
    get_viewport().size_changed.connect(resize_hud)
    resize_hud()
    var index := EDITIONS.find(profile)
    if index < 0:
        stop("unknown profile")
        return
    if verifying:
        await verify(index)
    elif not select(index):
        stop("invalid terrain")


func stop(message: String) -> void:
    printerr("TERRAIN_ERROR ", message)
    get_tree().quit(4)


func bar(bottom: bool) -> HBoxContainer:
    var panel := PanelContainer.new()
    var style := StyleBoxFlat.new()
    style.bg_color = Color("101b26ed")
    style.content_margin_left = 22
    style.content_margin_right = 22
    style.content_margin_top = 12
    style.content_margin_bottom = 12
    panel.add_theme_stylebox_override("panel", style)
    hud.add_child(panel)
    panel.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE if bottom else Control.PRESET_TOP_WIDE)
    if bottom:
        panel.grow_vertical = Control.GROW_DIRECTION_BEGIN
    var line := HBoxContainer.new()
    line.add_theme_constant_override("separation", 20)
    panel.add_child(line)
    return line


func build_hud() -> void:
    add_child(hud)
    var top := bar(false)
    for i in 2:
        var item := Button.new()
        item.text = "  %d   %s  " % [i+1, TITLE[i]]
        item.add_theme_font_size_override("font_size", 17)
        item.add_theme_color_override("font_disabled_color", Color("95ead9"))
        item.pressed.connect(switch_to.bind(i))
        top.add_child(item)
        tabs.append(item)
    top.add_child(status)
    status.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    status.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    var bottom := bar(true)
    bottom.add_child(inspector)
    inspector.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    inspector.add_theme_color_override("font_color", Color("95ead9"))
    help.add_theme_font_size_override("font_size", 14)
    bottom.add_child(help)


func resize_hud() -> void:
    var width := get_viewport().get_visible_rect().size.x
    status.visible = width >= 930
    help.visible = width >= 860
    help.text = "Shift + tragere deplasează   ·   T sus   ·   R reset   ·   H meniu"
    if width >= 1190:
        help.text = "Click selectează   ·   Tragere rotește   ·   " + help.text
    inspector.add_theme_font_size_override("font_size", 13 if width < 600 else 16)
    for i in 2:
        tabs[i].text = ("  %d   %s  " % [i+1, TITLE[i]]) if width >= 450 else EDITIONS[i]
    if active >= 0:
        update_camera()


func switch_to(index: int) -> void:
    if active != index and not select(index):
        inspector.text = "Fișier invalid. Se păstrează selecția anterioară."


func terrain_height(_index: int, height: float) -> float:
    return height


func select(index: int) -> bool:
    var file := FileAccess.open(folder.path_join(EDITIONS[index] + ".bwmesh"), FileAccess.READ)
    if not file or file.get_length() < 64 or file.get_length() > 32*1024*1024:
        return false
    var data := file.get_buffer(file.get_length())
    if data.size() < 64 or data.slice(0, 8).get_string_from_ascii() != "BWVIEW01" or data.decode_u32(8) != index+7:
        return false
    var nv := data.decode_u32(12)
    var nt := data.decode_u32(16)
    var dry := data.decode_u32(20)
    var w := data.decode_u32(24)
    var h := data.decode_u32(28)
    if nv < 3 or nv > 80000 or nt < 2 or nt > 130560 or nt % 2 or dry > nv:
        return false
    if w > 2048 or h > 2048 or (w == 0) != (h == 0) or w % 64 or h % 64:
        return false
    var at_faces := 32 + nv*12
    var at_dry := at_faces + nt*12
    var atlas := at_dry + dry*8
    if data.size() != atlas + w*h*4 + 32:
        return false
    var hasher := HashingContext.new()
    hasher.start(HashingContext.HASH_SHA256)
    hasher.update(data.slice(0, data.size()-32))
    var checksum := hasher.finish()
    if checksum != data.slice(data.size()-32) or (not expected_mesh.is_empty() and checksum.hex_encode() != expected_mesh):
        return false
    var points := PackedVector3Array()
    points.resize(nv)
    var vertex_data := data.slice(32, at_faces).to_float32_array()
    var bounds := AABB()
    for i in nv:
        var p := Vector3(vertex_data[i*3], vertex_data[i*3+1], vertex_data[i*3+2])
        if not p.is_finite() or p.y < 0 or p.y > 171 or p.x < 0 or p.z < 0 or p.x > 5120 or p.z > 5120:
            return false
        if fmod(p.x, 10.0) != 0.0 or fmod(p.z, 10.0) != 0.0:
            return false
        p.y = terrain_height(index,p.y)
        points[i] = p
        bounds = bounds.expand(p) if i else AABB(p, Vector3.ZERO)
    if bounds.size.x <= 0 or bounds.size.z <= 0:
        return false
    var indices := data.slice(at_faces, at_dry).to_int32_array()
    for i in indices:
        if i < 0 or i >= nv:
            return false
    for i in range(0, indices.size(), 3):
        var a := points[indices[i]]
        var b := points[indices[i+1]]
        var c := points[indices[i+2]]
        if (b-a).cross(c-a).y != 100.0:
            return false
    var arrays := []
    arrays.resize(Mesh.ARRAY_MAX)
    arrays[Mesh.ARRAY_VERTEX] = points
    arrays[Mesh.ARRAY_INDEX] = indices
    var material := StandardMaterial3D.new()
    material.cull_mode = BaseMaterial3D.CULL_DISABLED
    material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
    if w:
        if int(bounds.size.x)*2 != w*5 or int(bounds.size.z)*2 != h*5:
            return false
        var uv := PackedVector2Array()
        uv.resize(nv)
        for i in nv:
            var delta := points[i] - bounds.position
            uv[i] = Vector2(delta.x / bounds.size.x, delta.z / bounds.size.z)
        arrays[Mesh.ARRAY_TEX_UV] = uv
        var image := Image.create_from_data(w, h, false, Image.FORMAT_RGBA8, data.slice(atlas, data.size()-32))
        if image.is_empty() or image.generate_mipmaps() != OK:
            return false
        material.albedo_texture = ImageTexture.create_from_image(image)
        material.texture_repeat = false
        material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
        material.alpha_scissor_threshold = 0.3
    else:
        material.albedo_color = Color("4fb3a7")
    var mesh := ArrayMesh.new()
    mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
    if mesh.get_surface_count() != 1:
        return false
    var active_arrays := mesh.surface_get_arrays(0)
    if active_arrays[Mesh.ARRAY_VERTEX] != points or active_arrays[Mesh.ARRAY_INDEX] != indices:
        return false
    var shown: PackedVector3Array = active_arrays[Mesh.ARRAY_VERTEX]
    var owners := {}
    for i in range(at_dry, atlas, 8):
        var vertex := data.decode_u32(i)
        var elevation := data.decode_u32(i+4)
        if vertex >= nv or owners.has(vertex) or elevation < 5 or elevation > 255:
            return false
        if absf(shown[vertex].y - elevation*0.67) > Y_EPSILON:
            return false
        owners[vertex] = true
    var triangles := TriangleMesh.new()
    var faces := mesh.get_faces()
    if not triangles.create_from_faces(faces):
        return false
    if verifying:
        for i in [0, 3, faces.size()-3]:
            var middle := (faces[i]+faces[i+1]+faces[i+2])/3.0
            var probe := triangles.intersect_ray(middle+Vector3.UP*256, Vector3.DOWN)
            if probe.is_empty() or probe.position.distance_to(middle) > PICK_EPSILON:
                return false
    surface.mesh = mesh
    surface.material_override = material
    hit_map = triangles
    active = index
    center = bounds.get_center()
    radius = bounds.size.length()*0.5
    status.text = "%s vârfuri    ·    %s triunghiuri    ·    %s puncte uscate" % [nv, nt, dry]
    inspector.text = "Selectează un punct pentru altitudine"
    for i in 2:
        tabs[i].disabled = i == index
    reset_view(false)
    last_report = {"profile":EDITIONS[active], "vertices":nv, "triangles":nt, "dry":dry,
                   "first_y":shown[0].y, "atlas":[w,h], "digest":checksum.hex_encode()}
    return true


func reset_view(top: bool) -> void:
    angle = 0
    pitch = 1.5706 if top else 0.92
    zoom = 1.0
    pivot = center
    update_camera()


func update_camera() -> void:
    var direction := Vector3(sin(angle)*cos(pitch), sin(pitch), cos(angle)*cos(pitch))
    var size := get_viewport().get_visible_rect().size
    var aspect := minf(1, size.x / maxf(size.y, 1))
    camera.position = pivot + direction * radius * 2.55 * zoom / aspect
    camera.look_at(pivot, Vector3.UP)


func pick(pos: Vector2) -> void:
    var hit := hit_map.intersect_ray(camera.project_ray_origin(pos), camera.project_ray_normal(pos))
    if hit.is_empty():
        inspector.text = "În afara terenului"
        return
    var p: Vector3 = hit.position
    inspector.text = "X %.2f    Z %.2f    Altitudine %.3f    ·    △ %s" % [p.x, p.z, p.y, hit.face_index]


func _unhandled_input(event: InputEvent) -> void:
    if active < 0 or verifying:
        return
    camera_input(event)


func camera_input(event: InputEvent) -> void:
    if event is InputEventKey and event.pressed and not event.echo:
        match event.keycode:
            KEY_1: switch_to(0)
            KEY_2: switch_to(1)
            KEY_T: reset_view(true)
            KEY_R, KEY_HOME: reset_view(false)
            KEY_H: hud.visible = not hud.visible
            KEY_ESCAPE: get_tree().quit()
    elif event is InputEventMouseButton:
        if event.pressed:
            drag_distance = 0
            if event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
                zoom = clampf(zoom * (0.84 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0/0.84), 0.025, 4)
                update_camera()
        elif event.button_index == MOUSE_BUTTON_LEFT and drag_distance <= 3:
            pick(event.position)
    elif event is InputEventMouseMotion and event.button_mask:
        drag_distance += event.relative.length()
        if event.shift_pressed or event.button_mask & (MOUSE_BUTTON_MASK_RIGHT | MOUSE_BUTTON_MASK_MIDDLE):
            var pan: Vector3 = -event.relative.x*camera.basis.x + event.relative.y*camera.basis.y
            pivot += pan*zoom*radius*0.002
        elif event.button_mask & MOUSE_BUTTON_MASK_LEFT:
            angle -= event.relative.x*0.006
            pitch = clampf(pitch + event.relative.y*0.006, 0.15, 1.5706)
        update_camera()


func stable_viewport() -> bool:
    # A compositor may send further configure events after the first frame.
    var window := get_window()
    var size := window.size
    var since := Time.get_ticks_msec()
    var deadline := since + 2000
    while Time.get_ticks_msec() < deadline:
        await RenderingServer.frame_post_draw
        if window.size != size or get_viewport().get_visible_rect().size != Vector2(size):
            size = window.size
            since = Time.get_ticks_msec()
        elif Time.get_ticks_msec() - since >= 100:
            return true
    return false


func verify(first: int) -> void:
    var sequence := []
    var graphics := DisplayServer.get_name() != "headless"
    var first_image := PackedByteArray()
    for item in [first, 1-first, first]:
        if not select(item):
            stop("surface, visual heights or picks failed for " + EDITIONS[item])
            return
        if graphics:
            await RenderingServer.frame_post_draw
            var pixels := get_viewport().get_texture().get_image()
            last_report["viewport"] = [pixels.get_width(), pixels.get_height()]
            if sequence.is_empty():
                first_image = pixels.get_data()
            elif last_report["viewport"] != sequence[0]["viewport"]:
                stop("viewport changed during comparison")
                return
            elif item == first and pixels.get_data() != first_image:
                stop("different pixels on return")
                return
            var changed := 0
            var background := pixels.get_pixel(4, pixels.get_height()/2)
            for x in range(0, pixels.get_width(), 12):
                for y in range(80, pixels.get_height()-80, 12):
                    if pixels.get_pixel(x,y) != background:
                        changed += 1
            if changed < 25:
                stop("empty viewport")
                return
            last_report["visible_samples"] = changed
        sequence.append(last_report)
    if sequence[0] != sequence[2]:
        stop("geometry changed on return")
        return
    print("TERRAIN_OK ", JSON.stringify({"rendered":graphics, "sequence":sequence}))
    get_tree().quit(0)
