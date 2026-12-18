extends Node3D
## Presentation of the local three-cell trail. Playback never clocks the VM.

const SHADER = preload("res://intro_trail.gdshader")
const PACK_BYTES := 12296
const COUNT := 20
const IMPACT := 8867
var parts: Array[MeshInstance3D] = []
var cells: Array[Texture2D] = []
var digest := ""
var last := {}
var target := {}
var random := RandomNumberGenerator.new()


func clear() -> void:
    hide()
    for part in parts:
        remove_child(part)
        part.queue_free()
    parts.clear()
    cells.clear()
    last = {}
    target = {}
    digest = ""


func configure(folder: String, checksum: String) -> bool:
    clear()
    if checksum.is_empty():
        return true
    var file := FileAccess.open(folder.path_join("intro.bwfx"), FileAccess.READ)
    if not file or file.get_length() != PACK_BYTES:
        return false
    var data := file.get_buffer(PACK_BYTES)
    file.close()
    var sha := HashingContext.new()
    sha.start(HashingContext.HASH_SHA256)
    sha.update(data)
    if sha.finish().hex_encode() != checksum or data.slice(0,8).get_string_from_ascii() != "BWFX01\r\n":
        return false
    var image := Image.create_from_data(96,32,false,Image.FORMAT_RGBA8,data.slice(8))
    # Separate edges so bilinear filtering cannot bleed between the cells.
    for index in 3:
        cells.append(ImageTexture.create_from_image(image.get_region(Rect2i(index*32,0,32,32))))
    var mesh := QuadMesh.new()
    mesh.size = Vector2(2,2)
    for index in COUNT:
        var part := MeshInstance3D.new()
        part.mesh = mesh
        part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        var mat := ShaderMaterial.new()
        mat.shader = SHADER
        part.material_override = mat
        part.extra_cull_margin = 352 if index == 19 else 82
        parts.append(part)
        add_child(part)
    digest = checksum
    return true


func sync(state: Dictionary, reset: bool) -> void:
    last = target
    target = state.get("intro_effect",{})
    if reset or last.is_empty() or target.is_empty() or last.tick != target.tick:
        last = target
    visible = not target.is_empty() and not cells.is_empty()
    if visible:
        sample(1.0)


func paint(i: int, center: Vector3, cell: int, extent: Vector2, angle: float, alpha: float) -> void:
    var node := parts[i]
    node.visible = true
    node.position = center
    var mat: ShaderMaterial = node.material_override
    mat.set_shader_parameter("cell",cells[cell])
    mat.set_shader_parameter("extent",extent)
    mat.set_shader_parameter("angle",angle)
    mat.set_shader_parameter("opacity",alpha/255.0)


func point(values: Array) -> Vector3:
    return Vector3(values[0],values[1],values[2])


func sample(weight: float) -> void:
    if target.is_empty() or parts.is_empty():
        return
    var stamp := lerpf(last.elapsed_ms, target.elapsed_ms, weight)
    var center := point(last.position).lerp(point(target.position),weight)
    var axis := point(target.direction)
    # This stream is visual only. Replaying a stopped frame gives the same
    # orientation without consuming a single random value from the simulation.
    random.seed = 7381 + floori(stamp / 50.0)
    if stamp >= IMPACT:
        for i in range(3,COUNT):
            parts[i].hide()
        var remaining := IMPACT + 1500.0 - stamp
        var alpha := 242.0 if remaining > 1000.0 else floorf(50.0 + 205.0 * maxf(0.0,remaining)/1000.0)
        for i in 3:
            paint(i,center,0,Vector2.ONE*17.25,random.randf()*TAU,alpha if remaining > 0 else 0)
        return
    for i in 18:
        var size := 3.0+0.75*(19-i)
        if i < 5:
            size += random.randf_range(-2.0,2.0)
        if i >= 6:
            size *= 2.0
        paint(i, center-6.0*i*axis, 0 if i < 6 else 2, Vector2.ONE*size,
                random.randf()*TAU, floorf((19-i)*255.0/20.0))
    paint(18,center,2,Vector2(80,80),random.randf()*TAU,40.0)
    paint(19,center,1,Vector2(350,17.5),-PI/8.0+stamp*0.00015707963,14.0)
