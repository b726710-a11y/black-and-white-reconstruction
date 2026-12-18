extends Node3D
## Optional imported figures and a procedural fallback for inspecting VM
## residents. Poses never advance the VM or complete a requested clip.
const IntroRig := preload("res://intro_rig.gd")
const RESCUE_GESTURES := [279,307,340,397,398,399]
var imported: IntroRig
var model_scale := 1.0
var leg_swing := 0.0

const COATS := [Color("228586"), Color("c15735"), Color("465c9d")]
const SKIN := Color("e1a271")
const HAIR := Color("442b26")
const BOOTS := Color("533a34")
const TRIM := Color("ffcd68")
var legs: Array[Node3D] = []
var arms: Array[Node3D] = []
var walking := false
var facing := 0
var gesture_duration := 53.0
var replacing := false
var shade := MeshInstance3D.new()
var body := Node3D.new()
var upper := Node3D.new()
var gesture_start := 0
var gesture_id := 0
var gesture_cycles := 0
var gesture_side := 0.0
var gesture_weight := 0.0
var speaker_gesture := false
var arm_swing := 0.0
var walk_clip := 427
var walk_distance := 0.0
var step_length := 0.0
var sample_turn := 0.0


func oval(parent: Node3D, at: Vector3, size: Vector3, color: Color) -> MeshInstance3D:
    var mesh := SphereMesh.new()
    mesh.radial_segments = 12
    mesh.rings = 6
    var material := StandardMaterial3D.new()
    material.albedo_color = color
    material.roughness = 0.92
    mesh.material = material
    var part := MeshInstance3D.new()
    part.mesh = mesh
    part.position = at
    part.scale = size
    part.layers = 2
    parent.add_child(part)
    return part


func build(id: int) -> void:
    var coat: Color = COATS[id % COATS.size()]
    set_meta("pick", 0)
    set_meta("resident", id)
    add_child(body)
    body.add_child(upper)
    upper.position = Vector3.UP*0.83
    oval(body, Vector3.UP*1.12, Vector3(0.52,0.78,0.37), coat)
    oval(body, Vector3.UP*0.94, Vector3(0.51,0.15,0.38), BOOTS)
    oval(body, Vector3(0,0.94,0.19), Vector3(0.115,0.1,0.04), TRIM)
    oval(body, Vector3.UP*1.42, Vector3(0.44,0.16,0.38), TRIM)
    oval(body, Vector3.UP*1.65, Vector3(0.42,0.47,0.4), SKIN)
    oval(body, Vector3(0,1.77,-0.05), Vector3(0.46,0.32,0.43), HAIR)
    oval(body, Vector3(0,1.63,0.2), Vector3(0.085,0.11,0.09), SKIN)
    for sign_x in [-1.0,1.0]:
        var side := float(sign_x)
        oval(body, Vector3(side*0.083,1.68,0.182), Vector3(0.041,0.056,0.03), HAIR)
        var leg := Node3D.new()
        body.add_child(leg)
        legs.append(leg)
        leg.position = Vector3(side*0.126,0.83,0)
        oval(leg, Vector3.DOWN*0.305, Vector3(0.21,0.75,0.23), Color("354354"))
        oval(leg, Vector3(0,-0.63,0), Vector3(0.19,0.31,0.19), BOOTS)
        oval(leg, Vector3(0,-0.745,0.052), Vector3(0.21,0.17,0.34), BOOTS)
        var arm := Node3D.new()
        body.add_child(arm)
        arms.append(arm)
        arm.position = Vector3(side*0.246,1.35,0)
        arm.rotation.z = side*0.16
        oval(arm, Vector3.DOWN*0.103, Vector3(0.2,0.38,0.22), coat)
        oval(arm, Vector3(0,-0.375,0.04), Vector3(0.141,0.36,0.15), SKIN)
        oval(arm, Vector3(0,-0.55,0.066), Vector3(0.15,0.18,0.15), SKIN)
    # Keep both boots planted while the two speakers lean towards each other.
    for part in body.get_children():
        if part != upper and not legs.has(part):
            body.remove_child(part)
            upper.add_child(part)
            part.position.y -= upper.position.y
    var paint := StandardMaterial3D.new()
    paint.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
    paint.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
    paint.vertex_color_use_as_albedo = true
    paint.cull_mode = BaseMaterial3D.CULL_DISABLED
    shade.material_override = paint
    shade.mesh = ImmediateMesh.new()
    add_child(shade)


func use_model(asset: Dictionary, factor: float) -> void:
    if not imported and not asset.is_empty():
        imported = IntroRig.new()
        imported.setup(asset)
        body.add_child(imported)
    elif imported and not asset.is_empty() and imported.mesh != asset.mesh:
        imported.setup(asset)
    if imported:
        imported.visible = not asset.is_empty()
        model_scale = factor if imported.visible else 1.0
        imported.scale = Vector3.ONE*model_scale
        for part in body.get_children():
            if part != imported:
                part.visible = not imported.visible


func ground_shadow(terrain: TriangleMesh, lift: float) -> void:
    # Project onto the visible triangles, including where two slopes meet.
    var corners := PackedVector3Array()
    var disc: ImmediateMesh = shade.mesh
    disc.clear_surfaces()
    body.position.y = -lift
    for i in 14:
        var azimuth := TAU * float(i-1) / 12.0
        var at := position
        if i > 0:
            at += Vector3(0.61*cos(azimuth), 0, 0.43*sin(azimuth))*model_scale
        var hit := terrain.intersect_ray(at + Vector3.UP*256, Vector3.DOWN)
        if hit.is_empty():
            return
        if i == 0:
            # Keep the VM anchor intact even when its destination height
            # differs from the interpolated terrain under the figure.
            body.position.y += hit.position.y - position.y
        corners.append(hit.position + Vector3.UP*0.018 - position)
    shade.basis = basis.inverse()
    disc.surface_begin(Mesh.PRIMITIVE_TRIANGLES)
    for i in range(1,13):
        disc.surface_set_color(Color(0.021,0.015,0.012,0.66))
        disc.surface_add_vertex(corners[0])
        disc.surface_set_color(Color(0.021,0.015,0.012,0))
        disc.surface_add_vertex(corners[i])
        disc.surface_add_vertex(corners[i+1])
    disc.surface_end()


func has_clips() -> bool:
    return imported != null and imported.visible and not imported.clips.is_empty()


func present(point: Vector3, moving: bool, walk: Array, focus: Array, terrain: TriangleMesh,
             action := 427) -> void:
    walk_distance = float(walk[2]) * (10.0/65536.0)
    step_length = Vector2(walk[0],walk[1]).length() * (10.0/65536.0)
    walk_clip = action
    body.position.z = 0.0
    shade.position.z = 0.0
    var stride := walk_distance * TAU / 1.48
    if walk[0] or walk[1]:
        rotation.y = atan2(walk[0], walk[1])
    position = point
    walking = moving
    facing = 0
    if not focus.is_empty():
        # Script yaw is measured from +X towards +Z. This figure faces +Z.
        rotation.y = PI*0.5 - float(focus[4])
        facing = int(focus[3])
    var swing := sin(stride)*0.43 if walking else 0.0
    leg_swing = swing
    arm_swing = swing*0.8
    ground_shadow(terrain, 0.0 if has_clips() else 0.745 * model_scale * (1.0-cos(swing)))
    for i in 2:
        legs[i].rotation.x = swing if i else -swing
        arms[i].rotation.x = -legs[i].rotation.x * 0.8


func set_gesture(command: Array, turn: float) -> void:
    sample_turn = turn
    gesture_id = 0
    gesture_cycles = 0
    speaker_gesture = false
    replacing = false
    var clip := int(command[3]) if not command.is_empty() else 0
    var extended: bool = ((clip in [210,229,334,335,390,418] or clip in RESCUE_GESTURES)
        and has_clips() and imported.clips.has(clip))
    if not walking and (clip in [207,223,224,392,393,407] or extended):
        gesture_id = clip
        gesture_start = int(command[0])
        gesture_cycles = int(command[4])
        speaker_gesture = clip == 407
        replacing = clip in [392,393]
        # Two exit snapshots place the return to idle for 210 x 2 at +60.
        # 229 completes after 44 steps. The interrupted 418 uses its header.
        # Both swim saves agree on an 11-tick loop after the entry tick.
        gesture_duration = {207:18.0,210:30.0,229:44.0,334:30.0,335:30.0,390:11.0,
            407:15.0,393:45.0,392:40.0,418:56.0}.get(clip,53.0)
        # These gestures are in the 31-clip pack. Use the actual request
        # and the clip's visual duration, never the apparent actor in its label.
        if clip in RESCUE_GESTURES:
            gesture_duration = float(imported.clips[clip].ms) / 100.0
        gesture_side = 1.0 if clip in [223,392] else -1.0
    sample_gesture(turn)


func sample_clip(turn: float, elapsed: float) -> bool:
    if not has_clips():
        return false
    if walking:
        if walk_clip not in [379,383,384,427] or not imported.clips.has(walk_clip):
            return false
        # Visual phase estimate from the VM route. The clip's movement
        # vector must never move the actor a second time.
        var fractional := step_length*clampf(turn-sample_turn,0.0,1.0)
        # Apply the same fraction to the visual anchor and skeleton. Keep
        # the simulation node at its authoritative integral position.
        body.position.z = fractional if not facing else 0.0
        shade.position.z = body.position.z
        var distance := walk_distance + fractional
        var cycle := float(imported.clips[walk_clip].distance)*model_scale
        return cycle > 0.0 and imported.pose_clip(walk_clip,distance/cycle)
    if gesture_id and elapsed >= 0.0 and elapsed < gesture_cycles:
        return imported.pose_clip(gesture_id,fposmod(elapsed,1.0))
    return imported.pose_clip(385,turn*100.0/float(imported.clips[385].ms))


func sample_gesture(turn: float) -> void:
    # Our own visual pose. Only the VM answers the script completion query.
    var time := (turn - gesture_start)/gesture_duration
    if gesture_id in [334,335,390]:
        time = maxf(0.0,turn-gesture_start-1.0)/gesture_duration
    if gesture_id in RESCUE_GESTURES:
        # Keep the first pose for the entry tick. One-shot gestures remain
        # active through the last fractional tick before the VM reports done.
        var age := maxf(0.0, turn-gesture_start-1.0)
        if gesture_cycles == 1 and age < ceilf(gesture_duration):
            age = minf(age,gesture_duration-0.01)
        time = age/gesture_duration
    var t := fposmod(time, 1.0)
    gesture_weight = 0.0
    if time >= 0.0 and time < gesture_cycles:
        gesture_weight = smoothstep(0.03,0.34,t) * (1.0 - smoothstep(0.67,0.98,t))
    upper.rotation.x = 0.058*gesture_weight
    upper.rotation.y = 0.32*gesture_side*gesture_weight if replacing else 0.0
    upper.rotation.z = gesture_side*0.034*gesture_weight
    if speaker_gesture:
        # A short illustrative bow. Keep the legs anchored in the terrain.
        upper.rotation.x = 0.24*gesture_weight
        upper.rotation.z = 0.0
    if imported and imported.visible and not sample_clip(turn,time):
        imported.pose(leg_swing, gesture_weight, gesture_side*gesture_weight if replacing else 0.0, speaker_gesture)
    for i in 2:
        var side := 1.0 if i else -1.0
        arms[i].rotation.x = -side*arm_swing - (0.36 + side*0.08)*gesture_weight
        arms[i].rotation.z = side*(0.16 - 0.09*gesture_weight)
