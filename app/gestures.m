// Touchpad gestures that the UI library does not deliver: pinch and the two-finger double
// tap. A local monitor sees the events of this app only. It reads them and passes them on.
#import <AppKit/AppKit.h>
#include <math.h>
#include <stdint.h>

static id monitor;
static double zoom_log, at_x, at_y;
static uint64_t smart;

static void keep_place(NSEvent *e) {
    // An event without a window has its place in screen coordinates.
    NSWindow *w = e.window ?: NSApp.windows.firstObject;
    NSView *v = w.contentView;
    if (!v) return;
    NSPoint at = e.window ? e.locationInWindow : [w convertPointFromScreen:e.locationInWindow];
    NSPoint p = [v convertPoint:at fromView:nil];
    at_x = p.x;
    at_y = v.isFlipped ? p.y : v.bounds.size.height - p.y;
}

// Call on the main thread, after the window opened.
void retake_gesture_start(void) {
    if (monitor) return;
    monitor = [NSEvent addLocalMonitorForEventsMatchingMask:NSEventMaskMagnify | NSEventMaskSmartMagnify
                                                    handler:^NSEvent *(NSEvent *e) {
        keep_place(e);
        if (e.type == NSEventTypeSmartMagnify) smart++;
        else zoom_log += log(fmax(1.0 + e.magnification, 0.1));
        return e;
    }];
}

// The zoom since the last call: above 1 the fingers moved apart.
double retake_gesture_take_zoom(void) {
    double z = exp(zoom_log);
    zoom_log = 0;
    return z;
}

uint64_t retake_gesture_take_smart(void) {
    uint64_t n = smart;
    smart = 0;
    return n;
}

// Where the pointer was, in points from the top left of the window.
double retake_gesture_x(void) { return at_x; }
double retake_gesture_y(void) { return at_y; }

// The pointer shapes that the UI library does not have: 1 open hand, 2 closed hand, 3 cross.
// 0 gives the arrow back.
void retake_gesture_cursor(uint64_t shape) {
    NSCursor *c = shape == 1 ? NSCursor.openHandCursor
        : shape == 2 ? NSCursor.closedHandCursor
        : shape == 3 ? NSCursor.crosshairCursor : NSCursor.arrowCursor;
    if (NSCursor.currentCursor != c) [c set];
}

uint64_t retake_gesture_less_motion(void) {
    return NSWorkspace.sharedWorkspace.accessibilityDisplayShouldReduceMotion ? 1 : 0;
}
