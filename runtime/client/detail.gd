extends Node3D
## Inspect the final per-handle mesh selection. Only user-selected inline geometry.
const LIMIT := 1048576
var types := {}
var flags := {}
var special := {}
var opacity := PackedFloat32Array()
var pending := false


func decode_fade(report: Dictionary) -> bool:
    if not report.has("fade_commands"):
        return not report.has("fade_queries")
    var rows: Variant = report.get("fade_queries")
    var setup: Variant = report.fade_commands
    if not setup is Array or setup.size() != 2 or not integers(setup[0], 3) or not integers(setup[1], 3):
        return false
    if setup[0][1] != 241 or setup[0][2] != 0 or setup[1][1] != 242 or setup[0][0] != setup[1][0]:
        return false
    if int(setup[1][2]) not in [7, 10, 12] or not rows is Array or rows.size() > 4096:
        return false
    if rows.is_empty() and report.get("completed") == false and report.get("fade_finished") == 0:
        # A stopped scene can request an overlay before any turn has elapsed.
        # Keep the inspector visible and identify the pending transition.
        pending = true
        return true
    var word := PackedByteArray()
    word.resize(4)
    var last := 255.0
    for i in rows.size():
        var row: Variant = rows[i]
        if not integers(row, 3) or row[0] != setup[0][0] + maxi(0, i - 1) or row[1] > 1:
            return false
        word.encode_u32(0, int(row[2]))
        var value := word.decode_float(0)
        if not is_finite(value) or value < 0 or value > last or (i <= 1 and value != 255):
            return false
        if i > 0:
            opacity.append(value / 255.0)
        last = value
    return not opacity.is_empty() and last == 0 and report.get("fade_finished") == 1 and report.get("fade_alpha_word") == 0 and rows[-1][1] == 1


func reject() -> void:
    printerr("DETAIL_ERROR invalid report or geometry")
    get_tree().quit(4)


func integers(row: Variant, count: int) -> bool:
    if not row is Array or row.size() != count:
        return false
    for value in row:
        if typeof(value) not in [TYPE_FLOAT, TYPE_INT] or not (value >= 0 and value <= 4294967295 and value == floor(value)):
            return false
    return true


func ci_presentation(report: Dictionary) -> bool:
    if report.has("detail_mode7_handles") or report.has("fade_commands") or report.has("fade_queries"):
        return false
    var events: Variant = report.get("presentation_commands")
    if not events is Array or events.is_empty() or events.size() > 4096:
        return false
    var previous := 0
    var wide := false
    var influence := -1
    var started := 0
    var detail_index := 0
    for event in events:
        if not integers(event, 3) or event[0] < 1 or event[0] < previous:
            return false
        previous = int(event[0])
        if event[1] == 29 and event[2] <= 1 and bool(event[2]) != wide:
            wide = not wide
            if wide:
                started = previous
            else:
                while detail_index < report.detail_commands.size():
                    var tick: int = int(report.detail_commands[detail_index][0])
                    if tick < started:
                        return false
                    if tick > previous:
                        break
                    detail_index += 1
        elif event[1] == 319 and wide and int(event[2]) in [31, 32]:
            influence = 1 if event[2] == 31 else 0
        else:
            return false
    if report.get("widescreen") != int(wide):
        return false
    if detail_index < report.detail_commands.size() and (not wide or report.detail_commands[detail_index][0] < started):
        return false
    return not report.has("influence_visible") if influence < 0 else report.get("influence_visible") == influence


func decode(data: PackedByteArray) -> bool:
    var report: Variant = JSON.parse_string(data.get_string_from_utf8())
    if not report is Dictionary or report.get("profile") not in ["bw120", "ci"]:
        return false
    var ci: bool = report.profile == "ci"
    if not ci and report.has("influence_visible"):
        return false
    var allowed := [36, 78, 83] if ci else [49, 52, 53]
    var rows: Variant = report.get("detail_commands")
    var final_flags: Variant = report.get("resident_detail")
    if not rows is Array or rows.is_empty() or rows.size() > 4096 or not final_flags is Array:
        return false
    var previous := 0
    for row in rows:
        if not integers(row, 4) or row[0] < 1 or row[0] < previous or row[3] > 1:
            return false
        previous = int(row[0])
        var id := int(row[1])
        var subtype := int(row[2])
        if id < 1 or id > 4096 or subtype not in allowed or types.get(id, subtype) != subtype:
            return false
        types[id] = subtype
        flags[id] = int(row[3])
    if types.size() > (11 if ci else 8) or final_flags.size() != types.size():
        return false
    if ci and not ci_presentation(report):
        return false
    previous = 0
    for row in final_flags:
        if not integers(row, 2) or row[0] <= previous or flags.get(int(row[0]), -1) != row[1]:
            return false
        previous = int(row[0])
    var handles: Variant = report.get("detail_mode7_handles", [])
    if not handles is Array or handles.size() > types.size():
        return false
    for id in handles:
        if not integers([id], 1) or flags.get(int(id)) != 1 or types.get(int(id)) != 52 or special.has(int(id)):
            return false
        special[int(id)] = true
    return decode_fade(report)


func mesh_input(host: Node, path: String) -> ArrayMesh:
    # Validate the layout before decoding. The SDK performs the full manifest
    # and coordinate-bounds checks when creating a package.
    var data: PackedByteArray = host.read_bytes(path, LIMIT)
    var obj: Variant = JSON.parse_string(data.get_string_from_utf8())
    if not obj is Dictionary or obj.get("asset") != {"version": "2.0"} or obj.get("scene") != 0:
        return null
    for key in ["scenes", "nodes", "meshes", "buffers", "bufferViews", "accessors"]:
        if not obj.get(key) is Array or obj[key].size() != 1 or not obj[key][0] is Dictionary:
            return null
    if obj.scenes[0].get("nodes") != [0.0] or obj.nodes[0].get("mesh") != 0:
        return null
    var parts: Variant = obj.meshes[0].get("primitives")
    if not parts is Array or parts.size() != 1 or not parts[0] is Dictionary:
        return null
    if parts[0].get("attributes") != {"POSITION": 0.0} or parts[0].get("mode", 4) != 4 or parts[0].has("indices"):
        return null
    var view: Dictionary = obj.bufferViews[0]
    var accessor: Dictionary = obj.accessors[0]
    if view.get("buffer") != 0 or view.has("byteStride") or view.get("target", 34962) != 34962:
        return null
    if view.get("byteOffset", 0) != 0 or accessor.get("byteOffset", 0) != 0 or accessor.has("sparse"):
        return null
    if accessor.get("bufferView") != 0 or accessor.get("componentType") != 5126 or accessor.get("type") != "VEC3":
        return null
    var mesh: ArrayMesh = host.original_mesh(data)
    if not mesh:
        return null
    var count := mesh.surface_get_array_len(0)
    if accessor.get("count") != count or view.get("byteLength") != 12 * count or obj.buffers[0].get("byteLength") != 12 * count:
        return null
    return mesh


func start(args: PackedStringArray) -> void:
    if args.size() != 4 and not (args.size() == 5 and args[4] in ["--verify", "--verify-frame"]):
        reject()
        return
    var host := get_parent()
    if not decode(host.read_bytes(args[1], LIMIT)):
        reject()
        return
    var low := mesh_input(host, args[2])
    var high := mesh_input(host, args[3])
    if not low or not high or low.surface_get_array_len(0) >= high.surface_get_array_len(0):
        reject()
        return
    var ids := flags.keys()
    ids.sort()
    var camera := Camera3D.new()
    camera.projection = Camera3D.PROJECTION_ORTHOGONAL
    camera.keep_aspect = Camera3D.KEEP_WIDTH
    camera.size = 2.0 * ids.size()
    camera.position.z = 5
    add_child(camera)
    camera.current = true
    var results := PackedStringArray()
    for i in ids.size():
        var id: int = ids[i]
        var node := MeshInstance3D.new()
        node.mesh = high if flags[id] else low
        var mat := StandardMaterial3D.new()
        mat.cull_mode = BaseMaterial3D.CULL_DISABLED
        mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
        mat.albedo_color = Color("7cdcd2") if flags[id] else Color("ddb26f")
        node.material_override = mat
        var box := node.mesh.get_aabb()
        if box.get_longest_axis_size() < 0.0001:
            node.free()
            reject()
            return
        var factor := minf(1.25, 0.62 * ids.size()) / box.get_longest_axis_size()
        node.scale = Vector3.ONE * factor
        node.position = Vector3(2 * i + 1 - ids.size(), 0, 0) - box.get_center() * factor
        add_child(node)
        var caption := Label.new()
        caption.set_anchors_preset(Control.PRESET_TOP_LEFT)
        caption.position = Vector2((i + 0.12) * get_viewport().get_visible_rect().size.x / ids.size(), 28)
        caption.text = "#%d   /   %d   /   %s" % [id, types[id], "High" if flags[id] else "Base"]
        if ids.size() > 8:
            caption.text = "#%d\n%d\n%s" % [id, types[id], "High" if flags[id] else "Base"]
        if special.has(id):
            caption.text += "   /   Mode 7"
        if pending:
            caption.text += "\nFade pending"
        add_child(caption)
        results.append("%d=%d" % [id, node.mesh.surface_get_array_len(0)])
    if not opacity.is_empty():
        var screen := ColorRect.new()
        screen.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
        screen.mouse_filter = Control.MOUSE_FILTER_IGNORE
        add_child(screen)
        if args.has("--verify-frame"):
            if DisplayServer.get_name() == "headless":
                reject()
                return
            var previous_green := -1.0
            for index in [0, midpoint(), opacity.size() - 1]:
                screen.color = Color(0, 0, 0, opacity[index])
                await RenderingServer.frame_post_draw
                var sample := get_viewport().get_texture().get_image()
                if not sample or sample.is_empty():
                    reject()
                    return
                var green := sample.get_pixel(int(0.42 * sample.get_width() / ids.size()), int(sample.get_height() * 0.5)).g
                if green <= previous_green + 0.03 or (index == 0 and green > 0.01):
                    reject()
                    return
                previous_green = green
            print("FADE_FRAME 3")
        elif not args.has("--verify"):
            # Inspect each recorded turn. No timing decisions are sent back to the kernel.
            for alpha in opacity:
                screen.color = Color(0, 0, 0, alpha)
                await get_tree().create_timer(0.1).timeout
        screen.visible = false
    if args.has("--verify-frame"):
        if DisplayServer.get_name() == "headless":
            reject()
            return
        await RenderingServer.frame_post_draw
        var image := get_viewport().get_texture().get_image()
        if not image or image.is_empty():
            reject()
            return
        # Probe inside the left half of the two SDK test shapes. Both meshes
        # cover this point and their materials distinguish the chosen state.
        for i in ids.size():
            var x := int((i + 0.42) * image.get_width() / ids.size())
            var color := image.get_pixel(x, int(image.get_height() * 0.5))
            if color.g < 0.4 or absf(color.b-color.r) < 0.1 or (color.b > color.r) != bool(flags[ids[i]]):
                reject()
                return
            # At the same height only the two-triangle model covers the
            # opposite half. Check the silhouette independently of its tint.
            var other_x := int((i + 0.58) * image.get_width() / ids.size())
            var other := image.get_pixel(other_x, int(image.get_height() * 0.5))
            if (other.g > 0.4) != bool(flags[ids[i]]):
                reject()
                return
        print("DETAIL_FRAME ", image.get_width(), "x", image.get_height())
    print("DETAIL_PASS ", ",".join(results))
    if args.size() == 5:
        get_tree().quit(0)


func _unhandled_key_input(event: InputEvent) -> void:
    if event.is_action_pressed("ui_cancel"):
        get_tree().quit(0)


func midpoint() -> int:
    for i in opacity.size():
        if opacity[i] <= 0.5:
            return i
    return opacity.size() - 1
