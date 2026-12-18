[[vk::binding(0, 1)]]
[format("rgba8")]
RWTexture2D<float4> pixels;

[shader("compute")]
[numthreads(4,4,1)]
void main(uint3 id : SV_DispatchThreadID)
{
    if ((id.x + id.y) % 2 == 1)
        pixels[id.xy] = float4(1,0,1,1);
}
