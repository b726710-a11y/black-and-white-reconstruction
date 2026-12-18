extends MeshInstance3D
## Standalone workshop preview. Only start() creates a camera or handles keys.

const Rig := preload("res://intro_rig.gd")
const DIGEST := "09bc02f27f538d237ff28335ba8cfd670d9a158c5e76260e47c6cf70da585665"
const PACK_BYTES := 318040
const FILE := "cursor.bwhand"
const VERTICES := 141
const FACES := 169
const BONES := 22
const SLOTS := 26
const TEXELS := 256 * 256 * 4
const REFLECT := Basis(Vector3.LEFT, Vector3.UP, Vector3.BACK)
const GESTURES := [0, 12, 24, 42, 45, 48, 51]
const LABELS := ["Repaus", "Gata de prindere", "Deasupra obiectului", "Deplasare pe teren",
                 "Rotire", "Înclinare", "Zoom"]

var digest := ""
var parents := PackedInt32Array()
var clips := {}
var posed: Array[Transform3D] = []
var clip_id := -1
var clip_frame := -1
var mirrored := true
var binding := RID()
var _rest: Array[Basis] = []
var _parent_inverse: Array[Basis] = []
var _points := PackedVector3Array()
var _groups := PackedInt32Array()
var _meshes: Array[ArrayMesh] = []
var _studio: Node3D
var _camera: Camera3D
var _caption: Label
var _pause_button: Button
var _mode_button: Button
var _details: Label
var _individual := false
var _paused := false
var _choice := 0
var _elapsed := 0.0
var _span := 0.0
var _saved_fps := -1


func _enter_tree() -> void:
    if DisplayServer.get_name() != "headless":
        binding = RenderingServer.skeleton_create()
        RenderingServer.skeleton_allocate_data(binding, BONES)
        RenderingServer.instance_attach_skeleton(get_instance(), binding)
        if clip_id >= 0:
            _upload()
    set_process(_studio != null)
    set_process_unhandled_input(_studio != null)
    if clip_id < 0:
        hide()


func _exit_tree() -> void:
    _restore_fps()
    if binding.is_valid():
        RenderingServer.instance_attach_skeleton(get_instance(), RID())
        RenderingServer.free_rid(binding)
        binding = RID()


func _restore_fps() -> void:
    if _saved_fps >= 0:
        Engine.max_fps = _saved_fps
        _saved_fps = -1


func clear() -> void:
    _restore_fps()
    hide()
    set_process(false)
    set_process_unhandled_input(false)
    if _studio != null:
        remove_child(_studio)
        _studio.queue_free()
        _studio = null
        _camera = null
        _caption = null
        _pause_button = null
    _paused = false
    _choice = 0
    _elapsed = 0.0
    mesh = null
    digest = ""
    parents.clear()
    clips.clear()
    posed.clear()
    _rest.clear()
    _parent_inverse.clear()
    _points.clear()
    _groups.clear()
    _meshes.clear()
    clip_id = -1
    clip_frame = -1
    mirrored = true


static func _direct(folder: String) -> bool:
    if not folder.is_absolute_path() or "://" in folder or ".." in folder.replace("\\","/").split("/"):
        return false
    var path := folder.simplify_path()
    var directory := DirAccess.open(path)
    if directory == null or directory.is_link(FILE) or not directory.file_exists(FILE):
        return false
    while not path.get_file().is_empty() and path.get_base_dir() != path:
        var parent := DirAccess.open(path.get_base_dir())
        if parent == null or parent.is_link(path.get_file()):
            return false
        path = path.get_base_dir()
    return true


func configure(folder: String, checksum: String = DIGEST) -> bool:
    clear()
    if checksum.is_empty():
        return true
    if checksum != DIGEST or not _direct(folder):
        return false
    var raw := Rig.checked_file(folder.path_join(FILE), DIGEST, PACK_BYTES)
    if raw.size() != PACK_BYTES or raw.slice(0,8) != "BWCRS1\r\n".to_ascii_buffer():
        return false
    # The pinned digest covers the hierarchy, geometry, masks and motion table.
    parents = raw.slice(32,32+4*BONES).to_int32_array()
    var at := 32 + 4*BONES
    for i in BONES:
        var axes := Basis(Rig.read_vec(raw, at), Rig.read_vec(raw, at+12), Rig.read_vec(raw, at+24))
        var base := Basis.IDENTITY if i == 0 else _rest[parents[i]]
        _parent_inverse.append(base.inverse())
        _rest.append(base*axes)
        at += 48
    var normals := PackedVector3Array()
    var uvs := PackedVector2Array()
    _groups.resize(4*VERTICES)
    var weights := PackedFloat32Array()
    weights.resize(4*VERTICES)
    for i in VERTICES:
        _points.append(Rig.read_vec(raw,at))
        uvs.append(Vector2(raw.decode_float(at+12),raw.decode_float(at+16)))
        normals.append(Rig.read_vec(raw,at+20).normalized())
        _groups[4*i] = raw.decode_u32(at+32)
        weights[4*i] = 1.0
        at += 36
    var indices := raw.slice(at,at+12*FACES).to_int32_array()
    at += 12*FACES
    var image := Image.create_from_data(256,256,false,Image.FORMAT_RGBA8,raw.slice(at,at+TEXELS))
    if image.generate_mipmaps() != OK:
        clear()
        return false
    at += TEXELS
    var paint := StandardMaterial3D.new()
    paint.albedo_texture = ImageTexture.create_from_image(image)
    paint.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
    paint.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
    paint.roughness = 0.91
    var arrays := []
    arrays.resize(Mesh.ARRAY_MAX)
    arrays[Mesh.ARRAY_VERTEX] = _points
    arrays[Mesh.ARRAY_NORMAL] = normals
    arrays[Mesh.ARRAY_TEX_UV] = uvs
    arrays[Mesh.ARRAY_BONES] = _groups
    arrays[Mesh.ARRAY_WEIGHTS] = weights
    # Godot fronts are clockwise. Reflecting X reverses the winding once more.
    for mirror_x in [false,true]:
        var order := indices.duplicate()
        if not mirror_x:
            for i in range(0,order.size(),3):
                var first := order[i]
                order[i] = order[i+1]
                order[i+1] = first
        arrays[Mesh.ARRAY_INDEX] = order
        var model := ArrayMesh.new()
        model.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
        if model.get_surface_count() != 1:
            clear()
            return false
        model.surface_set_material(0,paint)
        _meshes.append(model)
    var reference: Array[Transform3D] = []
    for slot in SLOTS:
        var id := raw.decode_u32(at)
        var ms := raw.decode_u32(at+4)
        var count := raw.decode_u32(at+8)
        var loop := raw.decode_u32(at+12) == 1
        var rotation_mask := raw.decode_u32(at+16)
        var position_mask := raw.decode_u32(at+20)
        at += 24
        var frames: Array[Transform3D] = []
        for k in count:
            for i in BONES:
                var angles := Rig.read_vec(raw,at)
                var axes := Basis.from_euler(-angles, EULER_ORDER_YXZ)
                var pos := Rig.read_vec(raw,at+12)
                if (rotation_mask & (1 << i)) == 0:
                    axes = reference[i].basis
                if (position_mask & (1 << i)) == 0:
                    pos = reference[i].origin
                frames.append(Transform3D(axes,pos))
                at += 24
        if id == 0:
            reference = frames
        var period := float(ms) if loop else floorf(float(ms)*count/(count-1))
        clips[id] = {"ms":ms, "count":count, "loop":loop, "period":period,
                     "angles":rotation_mask, "positions":position_mask, "frames":frames}
    if at != PACK_BYTES or clips.size() != SLOTS:
        clear()
        return false
    posed.resize(BONES)
    mesh = _meshes[1]
    layers = 2
    digest = checksum
    return true


static func _key(data: Dictionary, bone: int, cursor: float) -> Transform3D:
    var count: int = data.count
    var frame := mini(floori(cursor),count-1)
    var fraction := cursor-frame
    var a: Transform3D = data.frames[frame*BONES+bone]
    var b: Transform3D = data.frames[((frame+1)%count)*BONES+bone]
    # The source normalizes each interpolated axis separately.
    var basis := Basis(a.basis.x.lerp(b.basis.x,fraction).normalized(),
                       a.basis.y.lerp(b.basis.y,fraction).normalized(),
                       a.basis.z.lerp(b.basis.z,fraction).normalized())
    return Transform3D(basis,a.origin.lerp(b.origin,fraction))


func _offset(locals: Array[Transform3D], id: int, pixels: float) -> void:
    if absf(pixels) < 0.0001 or not clips.has(id):
        return
    var data: Dictionary = clips[id]
    if data.loop:
        return
    var t := floorf((clampf(pixels,-80.0,80.0)+80.0)*float(data.ms)/160.0)
    var cursor := t*float(data.count)/float(data.period)
    var center := floori((float(data.count)-1.0)*0.5)
    for i in BONES:
        var key := _key(data,i,cursor)
        var neutral: Transform3D = data.frames[center*BONES+i]
        var local := locals[i]
        if data.angles & (1 << i):
            var parent := Basis.IDENTITY if i == 0 else _rest[parents[i]]
            var change := key.basis*neutral.basis.transposed()
            local.basis = _parent_inverse[i]*change*parent*local.basis
        if data.positions & (1 << i):
            local.origin += key.origin-neutral.origin
        locals[i] = local


func _upload() -> void:
    for i in BONES:
        RenderingServer.skeleton_bone_set_transform(binding,i,posed[i])


func sample(id: int, elapsed_ms: float, lag_px := Vector2.ZERO, mirror_x := true) -> bool:
    # ID zero is a valid resting pose. A negative sentinel hides the hand.
    if not clips.has(id) or not is_finite(elapsed_ms) or elapsed_ms < 0 or not lag_px.is_finite():
        hide()
        clip_id = -1
        clip_frame = -1
        return id == -1
    var data: Dictionary = clips[id]
    var ms := float(data.ms)
    var t := fmod(elapsed_ms,ms) if data.loop else minf(elapsed_ms,ms)
    var cursor := t*float(data.count)/float(data.period)
    var locals: Array[Transform3D] = []
    for i in BONES:
        var local := _key(data,i,cursor)
        local.basis = _parent_inverse[i]*local.basis*_rest[i]
        locals.append(local)
    if data.loop:
        _offset(locals,id+1,lag_px.x)
        _offset(locals,id+2,lag_px.y)
    var root := Transform3D(REFLECT if mirror_x else Basis.IDENTITY,Vector3.ZERO)
    for i in BONES:
        posed[i] = (root if i == 0 else posed[parents[i]])*locals[i]
    var box := AABB(posed[_groups[0]]*_points[0],Vector3.ZERO)
    for i in range(1,VERTICES):
        box = box.expand(posed[_groups[4*i]]*_points[i])
    custom_aabb = box.grow(1.0)
    if mirrored != mirror_x:
        mirrored = mirror_x
        mesh = _meshes[int(mirrored)]
    if binding.is_valid():
        _upload()
    clip_id = id
    clip_frame = mini(floori(cursor),int(data.count)-1)
    show()
    return true


func _verify() -> bool:
    if mesh.get_surface_count() != 1 or mesh.surface_get_array_len(0) != VERTICES or mesh.surface_get_array_index_len(0) != 3*FACES:
        return false
    var keys := 0
    for id in clips:
        var data: Dictionary = clips[id]
        for k in int(data.count):
            if not sample(id,k*float(data.period)/float(data.count)):
                return false
            for bone_pose in posed:
                if not bone_pose.is_finite():
                    return false
            keys += 1
    if keys != 89 or not sample(0,0,Vector2.ZERO,false):
        return false
    var wrist := posed[0].origin
    if not sample(0,0) or not posed[0].origin.is_equal_approx(REFLECT*wrist):
        return false
    if not sample(0,0,Vector2(36,-27)) or posed[0].origin.is_equal_approx(REFLECT*wrist):
        return false
    print("HAND_PREVIEW_PASS ",JSON.stringify({"digest":digest, "vertices":VERTICES, "faces":FACES,
                                               "bones":posed.size(), "slots":clips.size(), "keys":keys}))
    return true


func start(args: PackedStringArray) -> void:
    if _studio != null or get_viewport().get_camera_3d() != null:
        printerr("HAND_PREVIEW_ERROR occupied viewport")
        return
    if (args.size() not in [2,3] or args[0] != "--hand-preview"
            or (args.size() == 3 and args[2] != "--verify") or not configure(args[1])):
        printerr("HAND_PREVIEW_ERROR invalid arguments or cursor pack")
        get_tree().quit(3)
        return
    if args.size() == 3:
        var ok := _verify()
        if not ok:
            printerr("HAND_PREVIEW_ERROR motion check failed")
        get_tree().quit(0 if ok else 4)
        return
    _saved_fps = Engine.max_fps
    var window := get_window()
    if DisplayServer.get_name() != "headless":
        await RenderingServer.frame_post_draw
        var usable := DisplayServer.screen_get_usable_rect(window.current_screen)
        var available := (usable.size - Vector2i(44,90)).max(Vector2i(1,1))
        window.min_size = Vector2i(700,470).min(available)
        window.size = window.size.min(available)
        window.position = usable.position + (usable.size - window.size) / 2
    window.title = "Black & White · Atelierul mâinii"
    if _saved_fps == 0 or _saved_fps > 60:
        Engine.max_fps = 60
    _studio = Node3D.new()
    add_child(_studio)
    _camera = Camera3D.new()
    _camera.projection = Camera3D.PROJECTION_ORTHOGONAL
    _camera.keep_aspect = Camera3D.KEEP_HEIGHT
    _camera.cull_mask = layers
    _camera.far = 4096
    var backdrop := Environment.new()
    backdrop.background_mode = Environment.BG_COLOR
    backdrop.background_color = Color("101d2a")
    backdrop.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    backdrop.ambient_light_color = Color("e4f0ff")
    backdrop.ambient_light_energy = 0.62
    _camera.environment = backdrop
    _studio.add_child(_camera)
    _camera.current = true
    var sun := DirectionalLight3D.new()
    sun.rotation_degrees = Vector3(-32,-28,0)
    sun.light_color = Color("fff1dc")
    sun.light_energy = 1.12
    sun.light_cull_mask = layers
    _studio.add_child(sun)
    var overlay := CanvasLayer.new()
    _studio.add_child(overlay)
    var panel := VBoxContainer.new()
    overlay.add_child(panel)
    panel.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT,Control.PRESET_MODE_MINSIZE,18)
    panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
    var title := Label.new()
    title.text = "ATELIER     /     MÂNA JUCĂTORULUI"
    title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    title.add_theme_font_size_override("font_size",15)
    title.add_theme_color_override("font_color",Color("8ae6ce"))
    panel.add_child(title)
    _caption = Label.new()
    _caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    _caption.add_theme_font_size_override("font_size",22)
    panel.add_child(_caption)
    _details = Label.new()
    _details.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    _details.add_theme_color_override("font_color",Color("b1c8d8"))
    panel.add_child(_details)
    panel.add_spacer(false)
    var actions := HFlowContainer.new()
    actions.alignment = FlowContainer.ALIGNMENT_CENTER
    actions.add_theme_constant_override("h_separation",10)
    panel.add_child(actions)
    _button(actions,"← Anterior",func(): _select(-1,false))
    _button(actions,"Următor →",func(): _select(1,false))
    _mode_button = _button(actions,"Toate pistele · T",_toggle_mode)
    _button(actions,"Oglindire · M",func(): _select(0,true))
    _pause_button = _button(actions,"Pauză · Spațiu",_toggle)
    _button(actions,"Închide · Esc",func(): get_tree().quit())
    _select(0,false)
    set_process(true)
    set_process_unhandled_input(true)


func _button(row: Control, title: String, action: Callable) -> Button:
    var button := Button.new()
    button.text = title
    button.focus_mode = Control.FOCUS_NONE
    button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
    button.pressed.connect(action)
    row.add_child(button)
    return button


func _toggle_mode() -> void:
    var current := clip_id
    _individual = not _individual
    _choice = maxi(0,clips.keys().find(current) if _individual else GESTURES.find(current))
    _mode_button.text = "Gesturi · T" if _individual else "Toate pistele · T"
    _select(0,false)


func _select(step: int, flip: bool) -> void:
    var ids: Array = clips.keys() if _individual else GESTURES
    _choice = posmod(_choice+step,ids.size())
    if not flip:
        _elapsed = 0.0
    var id: int = ids[_choice]
    sample(id,0,Vector2.ZERO,not mirrored if flip else mirrored)
    var center := custom_aabb.get_center()
    _span = maxf(480.0,custom_aabb.get_longest_axis_size())
    _camera.position = center + Vector3(150,45,1650)
    _camera.look_at(to_global(center))
    var facing := "orientare inițială" if mirrored else "în oglindă"
    var label := "Pista %d" % id if _individual else str(LABELS[_choice])
    _caption.text = "%02d / %02d    ·    %s" % [_choice+1,ids.size(),label]
    _details.text = "%d ms   ·   %d cadre cheie   ·   %s" % [clips[id].ms,clips[id].count,facing]
    _draw_phase()


func _draw_phase() -> void:
    # A gentle two-axis sweep exercises the source correction tracks in the
    # workshop, including the stationary two-key rest cycle.
    var phase := _elapsed*TAU/6200.0
    if _individual:
        var track: int = clips.keys()[_choice]
        var span := float(clips[track].ms)
        sample(track,fmod(_elapsed,span if clips[track].loop else span+600.0),Vector2.ZERO,mirrored)
    else:
        sample(GESTURES[_choice],_elapsed,Vector2(30*sin(phase),20*sin(2*phase)),mirrored)
    var viewport := get_viewport().get_visible_rect().size
    var free_height := maxf(1.0,viewport.y-164.0)
    _camera.size = _span*1.35*viewport.y/maxf(1.0,minf(viewport.x,free_height))


func _toggle() -> void:
    _paused = not _paused
    _pause_button.text = "Reia · Spațiu" if _paused else "Pauză · Spațiu"


func _process(delta: float) -> void:
    if _studio == null:
        return
    if not _paused:
        _elapsed += delta*1000.0
    _draw_phase()


func _unhandled_input(event: InputEvent) -> void:
    if _studio == null or not event is InputEventKey or not event.pressed or event.echo:
        return
    match event.keycode:
        KEY_ESCAPE: get_tree().quit()
        KEY_LEFT: _select(-1,false)
        KEY_RIGHT: _select(1,false)
        KEY_M: _select(0,true)
        KEY_T: _toggle_mode()
        KEY_SPACE: _toggle()
        _: return
    get_viewport().set_input_as_handled()
