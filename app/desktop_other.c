// background.m and gestures.m for Linux and Windows. The UI library delivers a pinch there as
// the wheel with Ctrl, so the gesture functions have nothing to report.
#include <stdint.h>
#include <stdlib.h>
#ifdef _WIN32
#define COBJMACROS
#include <windows.h>
#include <shobjidl.h>
#endif

// menu.m for Linux and Windows: no native menus.
uint64_t retake_menu_install(void) { return 0; }
uint64_t retake_menu_next(void) { return 0; }
void retake_menu_state(uint64_t on, uint64_t can_panel, uint64_t panel_open) { (void)on; (void)can_panel; (void)panel_open; }
void retake_menu_takes(uint64_t current, uint64_t viewing) { (void)current; (void)viewing; }
void retake_menu_take(uint64_t number, const uint8_t *label, uint64_t len, uint64_t ready, uint64_t heard) {
    (void)number; (void)label; (void)len; (void)ready; (void)heard;
}

// The window host initializes COM on this thread. Ask for a filesystem directory,
// never a virtual shell location, and pass UTF-8 back to the file task.
int32_t retake_menu_export_folder(uint8_t *out, uint64_t cap) {
#ifdef _WIN32
    IFileOpenDialog *dialog = NULL;
    IShellItem *folder = NULL;
    PWSTR path = NULL;
    FILEOPENDIALOGOPTIONS options;
    HRESULT hr = CoCreateInstance(&CLSID_FileOpenDialog, NULL, CLSCTX_INPROC_SERVER,
                                  &IID_IFileOpenDialog, (void **)&dialog);
    if (FAILED(hr)) return -1;
    hr = IFileOpenDialog_GetOptions(dialog, &options);
    if (SUCCEEDED(hr)) hr = IFileOpenDialog_SetOptions(dialog, options | FOS_PICKFOLDERS |
        FOS_FORCEFILESYSTEM | FOS_PATHMUSTEXIST | FOS_NOCHANGEDIR);
    if (SUCCEEDED(hr)) hr = IFileOpenDialog_SetTitle(dialog, L"Export Song");
    if (SUCCEEDED(hr)) hr = IFileOpenDialog_SetOkButtonLabel(dialog, L"Export");
    if (SUCCEEDED(hr)) hr = IFileOpenDialog_Show(dialog, GetActiveWindow());
    if (SUCCEEDED(hr)) hr = IFileOpenDialog_GetResult(dialog, &folder);
    if (SUCCEEDED(hr)) hr = IShellItem_GetDisplayName(folder, SIGDN_FILESYSPATH, &path);
    int32_t result = hr == HRESULT_FROM_WIN32(ERROR_CANCELLED) ? 0 : -1;
    if (SUCCEEDED(hr)) {
        int n = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, path, -1,
                                    (char *)out, (int)cap, NULL, NULL);
        if (n > 1) result = n - 1;
    }
    CoTaskMemFree(path);
    if (folder) IShellItem_Release(folder);
    IFileOpenDialog_Release(dialog);
    return result;
#else
    // Linux uses the desktop dialog programs in menu.blood.
    (void)out; (void)cap;
    return -1;
#endif
}

void retake_gesture_start(void) {}
double retake_gesture_take_zoom(void) { return 1.0; }
uint64_t retake_gesture_take_smart(void) { return 0; }
double retake_gesture_x(void) { return 0.0; }
double retake_gesture_y(void) { return 0.0; }

// 1 open hand, 2 closed hand, 3 cross, 0 the arrow. On Linux the app uses the shapes of the UI
// library instead.
void retake_gesture_cursor(uint64_t shape) {
#ifdef _WIN32
    LPCWSTR name = shape == 1 ? (LPCWSTR)IDC_HAND : shape == 2 ? (LPCWSTR)IDC_SIZEALL
        : shape == 3 ? (LPCWSTR)IDC_CROSS : (LPCWSTR)IDC_ARROW;
    SetCursor(LoadCursorW(NULL, name));
#else
    (void)shape;
#endif
}

uint64_t retake_gesture_less_motion(void) {
#ifdef _WIN32
    BOOL moves = TRUE;
    return SystemParametersInfoW(SPI_GETCLIENTAREAANIMATION, 0, &moves, 0) && !moves;
#else
    return 0;
#endif
}

#ifdef _WIN32
static BOOL CALLBACK to_front(HWND w, LPARAM unused) {
    (void)unused;
    if (!IsWindowVisible(w) || GetWindow(w, GW_OWNER)) return TRUE;
    if (IsIconic(w)) ShowWindow(w, SW_RESTORE);
    if (!SetForegroundWindow(w)) FlashWindow(w, TRUE);
    return FALSE;
}
#endif

void retake_bg_order_front(void) {
#ifdef _WIN32
    EnumThreadWindows(GetCurrentThreadId(), to_front, 0);
#endif
}

int32_t retake_menu_audio_clip(const uint8_t *input, uint64_t len, uint8_t *out, uint64_t cap) {
    return -1;
}

// The desktop host orders its own window in Window.set_visible.
void retake_bg_front_plugin(const uint8_t *title, uint64_t len) {
    (void)title;
    (void)len;
}

uint64_t retake_bg_plugin_room(const uint8_t *title, uint64_t len) {
    (void)title;
    (void)len;
#ifdef _WIN32
    RECT area;
    if (SystemParametersInfoW(SPI_GETWORKAREA, 0, &area, 0)) return area.bottom - area.top;
#endif
    return 700;
}
