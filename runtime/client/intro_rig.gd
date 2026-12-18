extends MeshInstance3D
## Rigid vertex groups from a player's local BW introduction models.
## Rest positions and axes are already in the resident's +Z forward space.
const PARENTS := [-1,0,0,0,3,4,5,5,5,7,9,10,6,12,13,14,2,16,17,1,19,20]
const COUNT := 22
const TEXELS := 256 * 256 * 4
const CLIP_SIZE := 1150620
const SEVENTEEN_CLIP_SIZE := 518852
const FIFTEEN_CLIP_SIZE := 459676
const EARLIER_CLIP_SIZE := 345568
# Pack order, milliseconds, number of frames and cyclic flag.
const CLIP_ROWS := [
    [207,1666,16,1], [210,2833,29,0], [223,5133,52,0], [224,5133,52,0],
    [229,4266,42,1], [334,2866,28,1], [335,2866,28,1],
    [379,4733,47,1], [383,800,8,1], [384,800,8,1], [385,1000,10,1],
    [390,1000,10,1], [392,3833,38,1], [393,4333,43,1], [407,1333,14,0],
    [418,5600,56,1], [427,1000,10,1],
    [204,6666,66,1], [267,4000,40,1], [272,6000,60,1], [273,4600,46,1],
    [279,3466,35,0], [307,4866,49,0], [311,4000,40,1], [323,1266,12,1],
    [340,3333,33,1], [343,3633,36,1], [397,4266,42,1], [398,7333,73,1],
    [399,4166,41,1], [413,2500,25,1],
]

var binding := RID()
var anchors := PackedVector3Array()
var deformed: Array[Transform3D] = []
var prior := Vector4(INF, INF, INF, INF)
var clips := {}
var inverse_rest: Array[Transform3D] = []
var posed: Array[Transform3D] = []
var clip_id := 0
var clip_frame := -1
var clip_phase := 0.0


static func read_vec(raw: PackedByteArray, offset: int) -> Vector3:
    return Vector3(raw.decode_float(offset), raw.decode_float(offset+4), raw.decode_float(offset+8))


static func decode(raw: PackedByteArray, role: int) -> Dictionary:
    if (raw.size() < 32 or raw.slice(0,8) != "BWRIG1\r\n".to_ascii_buffer()
            or role not in [49,52,53] or raw.decode_u32(8) != role or raw.decode_u32(20) != COUNT):
        return {}
    var vertices := raw.decode_u32(12)
    var faces := raw.decode_u32(16)
    var mode := raw.decode_u32(24)
    var alpha := raw.decode_u32(28)
    if (vertices < 3 or vertices > 2048 or faces < 1 or faces > 2048
            or mode != (2 if role == 52 else 9) or alpha != (0 if role == 52 else 200)
            or raw.size() != 32 + COUNT*52 + vertices*36 + faces*12 + TEXELS):
        return {}
    var at := 32
    var bones: Array[Transform3D] = []
    var inverse: Array[Transform3D] = []
    var rest := PackedVector3Array()
    for i in COUNT:
        var parent := raw.decode_s32(at)
        var axes := Basis(read_vec(raw, at+4), read_vec(raw, at+16), read_vec(raw, at+28))
        var local := Transform3D(axes, read_vec(raw, at+40))
        if (parent != PARENTS[i] or not local.is_finite() or local.origin.length_squared() > 48.0
                or absf(absf(axes.determinant()) - 1.0) > 0.01):
            return {}
        for axis in 3:
            if absf(axes[axis].length_squared()-1.0) > 0.003:
                return {}
        if parent >= 0:
            local = bones[parent]*local
        bones.append(local)
        inverse.append(local.affine_inverse())
        rest.append(local.origin)
        at += 52
    var points := PackedVector3Array()
    var normals := PackedVector3Array()
    var uvs := PackedVector2Array()
    var groups := PackedInt32Array()
    var weights := PackedFloat32Array()
    groups.resize(vertices * 4)
    weights.resize(vertices * 4)
    for i in vertices:
        var point := read_vec(raw, at)
        var uv := Vector2(raw.decode_float(at+12), raw.decode_float(at+16))
        var normal := read_vec(raw, at+20)
        var bone := raw.decode_u32(at+32)
        if (not point.is_finite() or not normal.is_finite() or not uv.is_finite()
                or point.length_squared() > 48 or uv.length_squared() > 32
                or absf(normal.length_squared()-1.0) > 0.02 or bone >= COUNT):
            return {}
        points.append(point)
        uvs.append(uv)
        normals.append(normal.normalized())
        groups[4*i] = bone
        weights[4*i] = 1.0
        at += 36
    var indices := raw.slice(at, at+12*faces).to_int32_array()
    for index in indices:
        if index < 0 or index >= vertices:
            return {}
    var image := Image.create_from_data(256,256,false,Image.FORMAT_RGBA8,raw.slice(at+12*faces))
    if mode == 9:
        image.fix_alpha_edges()
    if image.generate_mipmaps() != OK:
        return {}
    var paint := StandardMaterial3D.new()
    paint.albedo_texture = ImageTexture.create_from_image(image)
    paint.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
    paint.roughness = 0.95
    paint.cull_mode = BaseMaterial3D.CULL_DISABLED
    if mode == 9:
        paint.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
        paint.alpha_scissor_threshold = float(alpha)/255.0
    var arrays := []
    arrays.resize(Mesh.ARRAY_MAX)
    arrays[Mesh.ARRAY_VERTEX] = points
    arrays[Mesh.ARRAY_NORMAL] = normals
    arrays[Mesh.ARRAY_TEX_UV] = uvs
    arrays[Mesh.ARRAY_INDEX] = indices
    arrays[Mesh.ARRAY_BONES] = groups
    arrays[Mesh.ARRAY_WEIGHTS] = weights
    var model := ArrayMesh.new()
    model.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
    if model.get_surface_count() != 1:
        return {}
    model.surface_set_material(0,paint)
    return {"mesh":model, "rest":rest, "inverse":inverse, "vertices":vertices, "triangles":faces}


static func decode_clips(raw: PackedByteArray) -> Dictionary:
    var counts := {EARLIER_CLIP_SIZE:12, FIFTEEN_CLIP_SIZE:15,
                   SEVENTEEN_CLIP_SIZE:17, CLIP_SIZE:CLIP_ROWS.size()}
    var expected := int(counts.get(raw.size(), 0))
    if (expected == 0 or raw.slice(0,8) != "BWANM1\r\n".to_ascii_buffer()
            or raw.decode_u32(8) != expected or raw.decode_u32(12) != COUNT):
        return {}
    var at := 16
    var result := {}
    for row in CLIP_ROWS:
        if result.size() == expected:
            break
        if expected < 15 and row[0] in [229,390,418]:
            continue
        if expected < 17 and row[0] in [334,335]:
            continue
        for field in 4:
            if raw.decode_u32(at+4*field) != row[field]:
                return {}
        var id := int(row[0])
        var distance := raw.decode_float(at+16)
        var moving := id in [267,379,383,384,407,427]
        if (not is_finite(distance) or (moving and (distance < 0.05 or distance >= 11.0))
                or (not moving and distance != 0.0)):
            return {}
        at += 20
        var poses: Array[Transform3D] = []
        var count := int(row[2])
        for index in count*COUNT:
            var bone := index % COUNT
            var axes := Basis(read_vec(raw, at), read_vec(raw, at+12), read_vec(raw, at+24))
            var offset := read_vec(raw, at+36)
            var limit := 3.0 if bone == 0 else 0.32
            var sign_det := -1.0 if bone == 15 else 1.0
            if (not axes.is_finite() or not offset.is_finite()
                    or absf(axes.determinant()-sign_det) >= 0.00001
                    or absf(offset.x) > limit or absf(offset.y) > limit or absf(offset.z) > limit):
                return {}
            for a in 3:
                for b in a+1:
                    if absf(axes[a].dot(axes[b]) - float(a == b)) >= 0.0024:
                        return {}
            poses.append(Transform3D(axes,offset))
            at += 48
        result[id] = {"poses":poses, "count":count, "ms":row[1], "loop":bool(row[3]),
                      "distance":distance}
    return result if at == raw.size() else {}


static func checked_file(path: String, checksum: String, limit: int) -> PackedByteArray:
    var file := FileAccess.open(path, FileAccess.READ)
    if not file or file.get_length() > limit:
        return PackedByteArray()
    var raw := file.get_buffer(file.get_length())
    var hashing := HashingContext.new()
    hashing.start(HashingContext.HASH_SHA256)
    if hashing.update(raw) != OK or hashing.finish().hex_encode() != checksum:
        return PackedByteArray()
    return raw


static func read_clips(folder: String, checksum: String) -> Dictionary:
    return decode_clips(checked_file(folder.path_join("residents/intro.bwanm"),checksum,CLIP_SIZE))


static func read_local(folder: String, role: int, checksum: String) -> Dictionary:
    var raw := checked_file(folder.path_join("residents/%d.bwrig" % role),checksum,384*1024)
    return decode(raw,role)


func setup(asset: Dictionary) -> void:
    anchors = asset.rest
    inverse_rest = asset.inverse
    clips = asset.get("clips",{})
    clip_id = 0
    clip_frame = -1
    clip_phase = 0.0
    prior = Vector4(INF, INF, INF, INF)
    mesh = asset.mesh
    layers = 2
    custom_aabb = AABB(Vector3(-1,-0.5,-1),Vector3(2,3,2))
    if not clips.is_empty():
        # Skip02 reaches behind the motion anchor by more than two units.
        custom_aabb = AABB(Vector3(-1,-1.5,-3),Vector3(2,4,4)) if clips.has(390) else AABB(Vector3(-1,-0.5,-3),Vector3(2,3,4))
        posed.resize(COUNT)
    deformed.resize(COUNT)


func _enter_tree() -> void:
    binding = RenderingServer.skeleton_create()
    RenderingServer.skeleton_allocate_data(binding,COUNT)
    RenderingServer.instance_attach_skeleton(get_instance(),binding)
    prior = Vector4(INF, INF, INF, INF)
    pose(0,0,0,false)


func _exit_tree() -> void:
    if binding.is_valid():
        RenderingServer.instance_attach_skeleton(get_instance(),RID())
        RenderingServer.free_rid(binding)
        binding = RID()


func pose_clip(id: int, phase: float) -> bool:
    # Headless RenderingServer has no skeleton RID. Pose evaluation is
    # still required for the exact same camera and animation checks.
    if not clips.has(id) or not is_finite(phase):
        return false
    if not binding.is_valid() and DisplayServer.get_name() != "headless":
        return false
    var data: Dictionary = clips[id]
    var count := int(data.count)
    var loop := bool(data.loop)
    var position_in_cycle := fposmod(phase,1.0) if loop else clampf(phase,0.0,1.0)
    if clip_id == id and clip_phase == position_in_cycle:
        return true
    clip_id = id
    clip_phase = position_in_cycle
    var ms := float(data.ms)
    var period := ms if loop else floorf(ms*count/(count-1))
    var cursor := clip_phase*ms*count/period
    clip_frame = mini(floori(cursor),count-1)
    var next := clip_frame+1
    if next == count:
        next = 0 if loop else clip_frame
    var fraction := cursor-clip_frame
    var keys: Array[Transform3D] = data.poses
    for i in COUNT:
        var a := keys[clip_frame*COUNT+i]
        var b := keys[next*COUNT+i]
        # Interpolate the local matrix components, including the wrist skew.
        var axes := Basis(a.basis.x.lerp(b.basis.x,fraction),
                          a.basis.y.lerp(b.basis.y,fraction),
                          a.basis.z.lerp(b.basis.z,fraction))
        var local := Transform3D(axes,a.origin.lerp(b.origin,fraction))
        posed[i] = local if i == 0 else posed[PARENTS[i]]*local
        deformed[i] = posed[i]*inverse_rest[i]
        if binding.is_valid():
            RenderingServer.skeleton_bone_set_transform(binding,i,deformed[i])
    return true


func pose(swing: float, gesture: float, twist: float, bow: bool) -> void:
    var now := Vector4(swing,gesture,twist,float(bow))
    if (clip_id == 0 and prior == now) or not binding.is_valid():
        return
    clip_id = 0
    clip_frame = -1
    clip_phase = 0.0
    prior = now
    # The vertices are in global rest space. Rotate each segment about
    # its rest joint, then inherit the parent's displacement. No local
    # axis decomposition is needed, including for the skewed wrists.
    for i in COUNT:
        var displacement := Transform3D.IDENTITY if i == 0 else deformed[PARENTS[i]]
        var rotation := Vector3.ZERO
        match i:
            1,2:
                rotation.x = swing if i == 2 else -swing
            16,19:
                rotation.x = 0.6*maxf(0.0, -swing if i == 16 else swing)
            3:
                rotation = Vector3((0.24 if bow else 0.058)*gesture,0.30*twist,0.032*twist)
            4:
                rotation.y = -0.22*swing
            8:
                rotation.y = 0.14*swing
                rotation.x = -0.09*gesture
            9,12:
                var side := 1.0 if i == 9 else -1.0
                rotation.x = -side*0.80*swing - (0.32 + side*0.09)*gesture
                rotation.z = side*0.12*gesture
            10,13:
                rotation.x = -0.25*gesture-absf(swing)*0.18
        if rotation != Vector3.ZERO:
            var turn := Basis.from_euler(rotation)
            displacement *= Transform3D(turn,anchors[i]-turn*anchors[i])
        deformed[i] = displacement
        RenderingServer.skeleton_bone_set_transform(binding,i,displacement)
