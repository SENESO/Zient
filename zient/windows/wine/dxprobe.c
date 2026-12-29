/*
 * Ask Direct3D for a device, draw one colour, and read the pixel back.
 *
 *   dxprobe.exe
 *
 * This exists to prove the graphics path on a machine with no GPU: Wine's
 * Direct3D 9 renders through OpenGL, and with llvmpipe that OpenGL is software.
 * If the pixel that comes back out of the render target is the colour that went
 * in, then the whole chain ran - d3d9, Wine's translation, OpenGL, the driver -
 * and it ran here.
 *
 * It is not a game test and does not pretend to be one. It draws one frame.
 */
#define COBJMACROS
#include <windows.h>
#include <d3d9.h>
#include <stdio.h>

#define WANT 0x3366CC

static int fail(const char *what, HRESULT hr)
{
    printf("dxprobe: %s (hr=0x%08lx)\n", what, (unsigned long)hr);
    return 1;
}

int main(void)
{
    IDirect3D9 *d3d;
    IDirect3DDevice9 *dev = NULL;
    IDirect3DTexture9 *tex = NULL;
    IDirect3DSurface9 *rt = NULL, *sys = NULL;
    D3DPRESENT_PARAMETERS pp;
    D3DADAPTER_IDENTIFIER9 id;
    D3DLOCKED_RECT locked;
    DWORD pixel = 0;
    HRESULT hr;

    d3d = Direct3DCreate9(D3D_SDK_VERSION);
    if (!d3d) return fail("Direct3DCreate9 returned nothing", E_FAIL);

    ZeroMemory(&id, sizeof id);
    hr = IDirect3D9_GetAdapterIdentifier(d3d, D3DADAPTER_DEFAULT, 0, &id);
    if (FAILED(hr)) return fail("no adapter to ask", hr);
    printf("adapter: %s\n", id.Description);
    printf("vendor: 0x%04x device: 0x%04x\n", (unsigned int)id.VendorId, (unsigned int)id.DeviceId);

    ZeroMemory(&pp, sizeof pp);
    pp.Windowed = TRUE;
    pp.SwapEffect = D3DSWAPEFFECT_DISCARD;
    pp.hDeviceWindow = GetDesktopWindow();
    pp.BackBufferFormat = D3DFMT_X8R8G8B8;
    pp.BackBufferWidth = 64;
    pp.BackBufferHeight = 64;
    pp.BackBufferCount = 1;

    hr = IDirect3D9_CreateDevice(d3d, D3DADAPTER_DEFAULT, D3DDEVTYPE_HAL,
                                 GetDesktopWindow(), D3DCREATE_SOFTWARE_VERTEXPROCESSING,
                                 &pp, &dev);
    if (FAILED(hr)) return fail("no Direct3D device", hr);

    hr = IDirect3DDevice9_CreateTexture(dev, 64, 64, 1, D3DUSAGE_RENDERTARGET,
                                        D3DFMT_X8R8G8B8, D3DPOOL_DEFAULT, &tex, NULL);
    if (FAILED(hr)) return fail("no render target texture", hr);
    hr = IDirect3DTexture9_GetSurfaceLevel(tex, 0, &rt);
    if (FAILED(hr)) return fail("no render target surface", hr);
    hr = IDirect3DDevice9_SetRenderTarget(dev, 0, rt);
    if (FAILED(hr)) return fail("could not set the render target", hr);
    hr = IDirect3DDevice9_Clear(dev, 0, NULL, D3DCLEAR_TARGET, D3DCOLOR_XRGB(0x33, 0x66, 0xCC), 1.0f, 0);
    if (FAILED(hr)) return fail("could not clear", hr);

    hr = IDirect3DDevice9_CreateOffscreenPlainSurface(dev, 64, 64, D3DFMT_X8R8G8B8,
                                                      D3DPOOL_SYSTEMMEM, &sys, NULL);
    if (FAILED(hr)) return fail("no system-memory surface", hr);
    hr = IDirect3DDevice9_GetRenderTargetData(dev, rt, sys);
    if (FAILED(hr)) return fail("could not read the render target back", hr);
    hr = IDirect3DSurface9_LockRect(sys, &locked, NULL, D3DLOCK_READONLY);
    if (FAILED(hr)) return fail("could not lock the readback", hr);
    pixel = *(DWORD *)locked.pBits;
    IDirect3DSurface9_UnlockRect(sys);

    printf("pixel: 0x%06lx\n", (unsigned long)(pixel & 0xFFFFFF));
    if ((pixel & 0xFFFFFF) != WANT) {
        printf("dxprobe: the frame came back as 0x%06lx, not 0x%06x\n",
               (unsigned long)(pixel & 0xFFFFFF), WANT);
        return 1;
    }

    IDirect3DSurface9_Release(sys);
    IDirect3DSurface9_Release(rt);
    IDirect3DTexture9_Release(tex);
    IDirect3DDevice9_Release(dev);
    IDirect3D9_Release(d3d);
    printf("dxprobe: drew 0x%06x and read it back\n", WANT);
    return 0;
}
