// Drive the modal dialog on its own UI thread. No system-wide key events.
#ifndef RETAKE_ISOLATED_DESKTOP
#error "Run tests/native.py on an isolated hosted desktop for the Windows picker test."
#endif
#include <assert.h>
#include <stdio.h>
#include "../../app/desktop_other.c"

static int command;
static BOOL CALLBACK respond(HWND window, LPARAM unused) {
    (void)unused;
    WCHAR title[64];
    if (IsWindowVisible(window) && GetWindowTextW(window, title, 64) &&
        wcscmp(title, L"Export Song") == 0 && GetDlgItem(window, command)) {
        PostMessageW(window, WM_COMMAND, MAKEWPARAM(command, BN_CLICKED), (LPARAM)GetDlgItem(window, command));
    }
    return TRUE;
}

static void CALLBACK timer(HWND window, UINT msg, UINT_PTR id, DWORD ticks) {
    (void)window; (void)msg; (void)id; (void)ticks;
    EnumThreadWindows(GetCurrentThreadId(), respond, 0);
}

int main(void) {
    assert(SUCCEEDED(CoInitializeEx(NULL, COINIT_APARTMENTTHREADED)));
    UINT_PTR handle = SetTimer(NULL, 0, 500, timer);
    assert(handle);
    uint8_t bytes[8192];
    command = IDCANCEL;
    assert(retake_menu_export_folder(bytes, sizeof bytes) == 0);
    command = IDOK;
    int n = retake_menu_export_folder(bytes, sizeof bytes);
    KillTimer(NULL, handle);
    assert(n > 0 && n < sizeof bytes);
    WCHAR path[8192];
    int chars = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, (LPCSTR)bytes, n, path, 8191);
    assert(chars > 0);
    path[chars] = 0;
    DWORD attrs = GetFileAttributesW(path);
    assert(attrs != INVALID_FILE_ATTRIBUTES && (attrs & FILE_ATTRIBUTE_DIRECTORY));
    CoUninitialize();
    puts("ok   Windows export dialog cancelled then returned an existing directory");
}
