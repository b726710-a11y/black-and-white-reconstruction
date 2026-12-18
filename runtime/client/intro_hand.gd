extends MeshInstance3D
## The VM supplies the active clip, its local time and the object transform.

const Rig := preload("res://intro_rig.gd")
const DIGEST := "057e0185ecaa81a8b952a4684e4ce04c6d045ec95632d1212105d62a321ce392"
const PACK_BYTES := 309384
const VERTICES := 137
const FACES := 169
const BONES := 22
const TEXELS := 256 * 256 * 4
const CLIPS := [[2,766,8,0], [1,3066,30,1]]

var binding := RID()
var parents := PackedInt32Array()
var posed: Array[Transform3D] = []
var clips := {}
var digest := ""
var clip_id := 0
var clip_frame := -1
var clip_ms := 0.0


func _enter_tree() -> void:
    if DisplayServer.get_name() != "headless":
        binding = RenderingServer.skeleton_create()
        RenderingServer.skeleton_allocate_data(binding, BONES)
        RenderingServer.instance_attach_skeleton(get_instance(), binding)
    if clip_id:
        sample(clip_id, clip_ms)
    else:
        hide()


func _exit_tree() -> void:
    if binding.is_valid():
        RenderingServer.instance_attach_skeleton(get_instance(), RID())
        RenderingServer.free_rid(binding)
        binding = RID()


func clear() -> void:
    hide()
    mesh = null
    digest = ""
    parents.clear()
    clips.clear()
    posed.clear()
    clip_id = 0
    clip_frame = -1
    clip_ms = 0.0


func configure(folder: String, checksum: String) -> bool:
    clear()
    if checksum.is_empty():
        return true
    if checksum != DIGEST:
        return false
    var raw := Rig.checked_file(folder.path_join("intro.bwhand"), checksum, PACK_BYTES)
    if raw.size() != PACK_BYTES or raw.slice(0,8).get_string_from_ascii() != "BWHND1\r\n":
        return false
    # The digest binds the fixed geometry, hierarchy and exact clip layout.
    parents = raw.slice(32,32+4*BONES).to_int32_array()
    var at := 32 + 4*BONES
    var points := PackedVector3Array()
    var normals := PackedVector3Array()
    var uvs := PackedVector2Array()
    var groups := PackedInt32Array()
    var weights := PackedFloat32Array()
    groups.resize(VERTICES*4)
    weights.resize(VERTICES*4)
    for i in VERTICES:
        points.append(Rig.read_vec(raw, at))
        uvs.append(Vector2(raw.decode_float(at+12), raw.decode_float(at+16)))
        normals.append(Rig.read_vec(raw, at+20).normalized())
        groups[4*i] = raw.decode_u32(at+32)
        weights[4*i] = 1.0
        at += 36
    var arrays := []
    arrays.resize(Mesh.ARRAY_MAX)
    arrays[Mesh.ARRAY_VERTEX] = points
    arrays[Mesh.ARRAY_NORMAL] = normals
    arrays[Mesh.ARRAY_TEX_UV] = uvs
    arrays[Mesh.ARRAY_INDEX] = raw.slice(at, at+12*FACES).to_int32_array()
    arrays[Mesh.ARRAY_BONES] = groups
    arrays[Mesh.ARRAY_WEIGHTS] = weights
    at += 12*FACES
    var image := Image.create_from_data(256,256,false,Image.FORMAT_RGBA8,raw.slice(at,at+TEXELS))
    if image.generate_mipmaps() != OK:
        return false
    at += TEXELS
    var material := StandardMaterial3D.new()
    material.albedo_texture = ImageTexture.create_from_image(image)
    material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
    material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
    material.cull_mode = BaseMaterial3D.CULL_DISABLED
    var model := ArrayMesh.new()
    model.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
    if model.get_surface_count() != 1:
        return false
    model.surface_set_material(0, material)
    for row in CLIPS:
        var keys: Array[Transform3D] = []
        at += 16
        for i in int(row[2])*BONES:
            var axes := Basis(Rig.read_vec(raw, at), Rig.read_vec(raw, at+12), Rig.read_vec(raw, at+24))
            keys.append(Transform3D(axes, Rig.read_vec(raw, at+36)))
            at += 48
        clips[row[0]] = {"keys":keys, "ms":row[1], "count":row[2], "loop":bool(row[3])}
    if at != raw.size():
        clear()
        return false
    posed.resize(BONES)
    mesh = model
    layers = 2
    digest = checksum
    return true


func sample(id: int, elapsed_ms: float) -> bool:
    if (id == 0 or not clips.has(id) or not is_finite(elapsed_ms)
            or elapsed_ms < 0 or elapsed_ms >= clips[id].ms):
        hide()
        clip_id = 0
        clip_frame = -1
        clip_ms = 0.0
        return id == 0
    var data: Dictionary = clips[id]
    var ms := float(data.ms)
    var count := int(data.count)
    var loop := bool(data.loop)
    var period := ms if loop else floorf(ms*count/(count-1))
    var cursor := elapsed_ms*count/period
    clip_id = id
    clip_frame = mini(floori(cursor), count-1)
    clip_ms = elapsed_ms
    var fraction := cursor-clip_frame
    var next := clip_frame+1
    if next == count:
        next = 0 if loop else clip_frame
    var keys: Array[Transform3D] = data["keys"]
    for i in BONES:
        var a := keys[clip_frame*BONES+i]
        var b := keys[next*BONES+i]
        var axes := Basis(a.basis.x.lerp(b.basis.x, fraction),
                          a.basis.y.lerp(b.basis.y, fraction),
                          a.basis.z.lerp(b.basis.z, fraction))
        var local := Transform3D(axes, a.origin.lerp(b.origin, fraction))
        # Vertices and normals are already joint-local, each with a single weight.
        posed[i] = local if i == 0 else posed[parents[i]]*local
        if binding.is_valid():
            RenderingServer.skeleton_bone_set_transform(binding, i, posed[i])
    # The wrist travels much farther than the hand is wide. Bound this pose
    # by its joints and the largest measured local vertex radius (< 285).
    var box := AABB(posed[1].origin, Vector3.ZERO)
    for i in range(2, BONES):
        box = box.expand(posed[i].origin)
    custom_aabb = box.grow(320.0)
    show()
    return true
