#include <SDL3/SDL.h>
#include <cstdio>
#include <cstring>

// The render pass leaves green pixels. A compute dispatch overwrites odd cells.
#define CHECK(expr) do { if (!(expr)) { std::fprintf(stderr, "%s failed (%s)\n", #expr, SDL_GetError()); return 1; } } while(false)

int main() {
    CHECK(SDL_GetVersion() == SDL_VERSION);
    CHECK(SDL_Init(SDL_INIT_VIDEO));
    auto *gpu = SDL_CreateGPUDevice(SDL_GPU_SHADERFORMAT_SPIRV, false, "vulkan");
    CHECK(gpu);
    auto props = SDL_GetGPUDeviceProperties(gpu);
    CHECK(props);
    CHECK(std::strcmp(SDL_GetGPUDeviceDriver(gpu), "vulkan") == 0);

    SDL_GPUComputePipelineCreateInfo info{};
    auto *bytes = SDL_LoadFile("check.spv", &info.code_size);
    CHECK(bytes);
    info.code = static_cast<Uint8 *>(bytes);
    info.entrypoint = "main";
    info.format = SDL_GPU_SHADERFORMAT_SPIRV;
    info.num_readwrite_storage_textures = 1;
    info.threadcount_x = info.threadcount_y = 4;
    info.threadcount_z = 1;
    auto *pipeline = SDL_CreateGPUComputePipeline(gpu, &info);
    SDL_free(bytes);
    CHECK(pipeline);

    SDL_GPUTextureCreateInfo texture{};
    texture.type = SDL_GPU_TEXTURETYPE_2D;
    texture.format = SDL_GPU_TEXTUREFORMAT_R8G8B8A8_UNORM;
    texture.usage = SDL_GPU_TEXTUREUSAGE_COLOR_TARGET | SDL_GPU_TEXTUREUSAGE_COMPUTE_STORAGE_WRITE;
    texture.width = texture.height = 4;
    texture.layer_count_or_depth = texture.num_levels = 1;
    auto *target = SDL_CreateGPUTexture(gpu, &texture);
    CHECK(target);
    SDL_GPUTransferBufferCreateInfo transfer{SDL_GPU_TRANSFERBUFFERUSAGE_DOWNLOAD, 64, 0};
    auto *buffer = SDL_CreateGPUTransferBuffer(gpu, &transfer);
    CHECK(buffer);
    auto *cmd = SDL_AcquireGPUCommandBuffer(gpu);
    CHECK(cmd);
    SDL_GPUColorTargetInfo color{};
    color.texture = target;
    color.clear_color = {0, 1, 0, 1};
    color.load_op = SDL_GPU_LOADOP_CLEAR;
    color.store_op = SDL_GPU_STOREOP_STORE;
    auto *render = SDL_BeginGPURenderPass(cmd, &color, 1, nullptr);
    CHECK(render);
    SDL_EndGPURenderPass(render);
    SDL_GPUStorageTextureReadWriteBinding binding{};
    binding.texture = target;
    auto *compute = SDL_BeginGPUComputePass(cmd, &binding, 1, nullptr, 0);
    CHECK(compute);
    SDL_BindGPUComputePipeline(compute, pipeline);
    SDL_DispatchGPUCompute(compute, 1, 1, 1);
    SDL_EndGPUComputePass(compute);

    auto *copy = SDL_BeginGPUCopyPass(cmd);
    CHECK(copy);
    SDL_GPUTextureRegion region{};
    region.texture = target;
    region.w = region.h = 4;
    region.d = 1;
    SDL_GPUTextureTransferInfo destination{buffer, 0, 4, 4};
    SDL_DownloadFromGPUTexture(copy, &region, &destination);
    SDL_EndGPUCopyPass(copy);
    auto *fence = SDL_SubmitGPUCommandBufferAndAcquireFence(cmd);
    CHECK(fence);
    CHECK(SDL_WaitForGPUFences(gpu, true, &fence, 1));
    auto *data = static_cast<const Uint8 *>(SDL_MapGPUTransferBuffer(gpu, buffer, false));
    CHECK(data);
    constexpr Uint8 expected[][4] = {{0,255,0,255}, {255,0,255,255}};
    int matches = 0;
    for (int i = 0; i < 16; ++i)
        matches += std::memcmp(data + i * 4, expected[(i + i/4) % 2], 4) == 0;
    std::printf("%d\n%s\n%s\n%s\n%d\n", SDL_GetVersion(), SDL_GetGPUDeviceDriver(gpu),
                SDL_GetStringProperty(props, SDL_PROP_GPU_DEVICE_NAME_STRING, "unknown"),
                SDL_GetStringProperty(props, SDL_PROP_GPU_DEVICE_DRIVER_VERSION_STRING, "unknown"),
                matches);
    SDL_UnmapGPUTransferBuffer(gpu, buffer);
    SDL_ReleaseGPUFence(gpu, fence);
    SDL_ReleaseGPUTransferBuffer(gpu, buffer);
    SDL_ReleaseGPUTexture(gpu, target);
    SDL_ReleaseGPUComputePipeline(gpu, pipeline);
    SDL_DestroyGPUDevice(gpu);
    SDL_Quit();
    return matches == 16 ? 0 : 1;
}
