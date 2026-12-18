/* Independent Windows ABI probe. No game files, input acquisition or display mode changes. */
#define DIRECTDRAW_VERSION 0x0700
#define DIRECT3D_VERSION 0x0700
#define DIRECTINPUT_VERSION 0x0700
#define COBJMACROS
#include <windows.h>
#include <ddraw.h>
#include <d3d.h>
#include <dinput.h>
#include <stdio.h>

#define CHECK(call) do { HRESULT hr = (call); if (FAILED(hr)) { \
    fprintf(stderr, "%s: 0x%08lx\n", #call, (unsigned long)hr); goto cleanup; } } while (0)

static BOOL CALLBACK adapter(GUID *id, char *description, char *driver, void *count) {
    (void)id; (void)description; (void)driver;
    ++*(int *)count;
    return DDENUMRET_OK;
}

int main(void) {
    int status = 1, adapters = 0, inside = 0, outside = 0;
    HINSTANCE app = GetModuleHandleA(NULL);
    HWND window = CreateWindowA("STATIC", "DX7 test", WS_POPUP, 0, 0, 64, 64, NULL, NULL, app, NULL);
    IDirectDraw7 *dd = NULL;
    IDirectDrawSurface7 *target = NULL;
    IDirect3D7 *d3d = NULL;
    IDirect3DDevice7 *device = NULL;
    IDirectInputA *input = NULL;
    IDirectInputDeviceA *mouse = NULL;
    DDDEVICEIDENTIFIER2 gpu = {0};
    DDSURFACEDESC2 desc = {0}, pixels = {0};
    const DWORD foreground = 0xff25dfb2, background = 0xff13263b;
    struct Vertex { float x, y, z, rhw; DWORD color; } vertices[] = {
        {8, 8, 0.5f, 1, foreground}, {56, 8, 0.5f, 1, foreground}, {8, 56, 0.5f, 1, foreground}
    };

    if (!window) {
        fprintf(stderr, "CreateWindowA: %lu\n", GetLastError());
        return 2;
    }
    CHECK(DirectDrawEnumerateA(adapter, &adapters));
    CHECK(DirectDrawCreateEx(NULL, (void **)&dd, &IID_IDirectDraw7, NULL));
    CHECK(IDirectDraw7_SetCooperativeLevel(dd, window, DDSCL_NORMAL));
    CHECK(IDirectDraw7_GetDeviceIdentifier(dd, &gpu, 0));
    CHECK(IDirectDraw7_QueryInterface(dd, &IID_IDirect3D7, (void **)&d3d));
    desc.dwSize = sizeof(desc);
    desc.dwFlags = DDSD_WIDTH | DDSD_HEIGHT | DDSD_CAPS | DDSD_PIXELFORMAT;
    desc.dwWidth = desc.dwHeight = 64;
    desc.ddsCaps.dwCaps = DDSCAPS_OFFSCREENPLAIN | DDSCAPS_3DDEVICE | DDSCAPS_VIDEOMEMORY;
    desc.ddpfPixelFormat.dwSize = sizeof(DDPIXELFORMAT);
    desc.ddpfPixelFormat.dwFlags = DDPF_RGB;
    desc.ddpfPixelFormat.dwRGBBitCount = 32;
    desc.ddpfPixelFormat.dwRBitMask = 0xff0000;
    desc.ddpfPixelFormat.dwGBitMask = 0xff00;
    desc.ddpfPixelFormat.dwBBitMask = 0xff;
    CHECK(IDirectDraw7_CreateSurface(dd, &desc, &target, NULL));
    CHECK(IDirect3D7_CreateDevice(d3d, &IID_IDirect3DHALDevice, target, &device));
    CHECK(IDirect3DDevice7_SetRenderState(device, D3DRENDERSTATE_CULLMODE, D3DCULL_NONE));
    CHECK(IDirect3DDevice7_SetRenderState(device, D3DRENDERSTATE_ZENABLE, FALSE));
    CHECK(IDirect3DDevice7_SetTextureStageState(device, 0, D3DTSS_COLOROP, D3DTOP_SELECTARG1));
    CHECK(IDirect3DDevice7_SetTextureStageState(device, 0, D3DTSS_COLORARG1, D3DTA_DIFFUSE));
    CHECK(IDirect3DDevice7_Clear(device, 0, NULL, D3DCLEAR_TARGET, background, 1, 0));
    CHECK(IDirect3DDevice7_BeginScene(device));
    CHECK(IDirect3DDevice7_DrawPrimitive(device, D3DPT_TRIANGLELIST, D3DFVF_XYZRHW | D3DFVF_DIFFUSE,
                                        vertices, 3, 0));
    CHECK(IDirect3DDevice7_EndScene(device));
    pixels.dwSize = sizeof(pixels);
    CHECK(IDirectDrawSurface7_Lock(target, NULL, &pixels, DDLOCK_READONLY | DDLOCK_WAIT, NULL));
    int wrong = 0;
    for (int y = 0; y < 64; ++y) {
        const DWORD *row = (const DWORD *)((const char *)pixels.lpSurface + y * pixels.lPitch);
        for (int x = 0; x < 64; ++x) {
            const DWORD rgb = row[x] & 0xffffff;
            const int bright = rgb == (foreground & 0xffffff);
            const int dark = rgb == (background & 0xffffff);
            inside += bright;
            outside += dark;
            /* Exclude edge ties from position checks, but still require a valid color. */
            if (x >= 9 && y >= 9 && x+y < 62) wrong += !bright;
            if (x < 7 || y < 7 || x+y > 65) wrong += !dark;
        }
    }
    CHECK(IDirectDrawSurface7_Unlock(target, NULL));
    CHECK(DirectInputCreateA(app, DIRECTINPUT_VERSION, &input, NULL));
    CHECK(IDirectInput_CreateDevice(input, &GUID_SysMouse, &mouse, NULL));
    printf("{\"bits\":%u,\"adapters\":%d,\"vendor_id\":%lu,\"device_id\":%lu,"
           "\"triangle\":%d,\"background\":%d,\"position_errors\":%d,\"mouse_created\":true}\n",
           (unsigned)(sizeof(void *)*8), adapters, gpu.dwVendorId, gpu.dwDeviceId, inside, outside, wrong);
    status = !(adapters > 0 && inside + outside == 4096 && !wrong);
cleanup:
    if (mouse) IDirectInputDevice_Release(mouse);
    if (input) IDirectInput_Release(input);
    if (device) IDirect3DDevice7_Release(device);
    if (d3d) IDirect3D7_Release(d3d);
    if (target) IDirectDrawSurface7_Release(target);
    if (dd) IDirectDraw7_Release(dd);
    DestroyWindow(window);
    return status;
}
